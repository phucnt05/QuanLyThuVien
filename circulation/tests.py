from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from catalog.models import Book
from circulation import services
from circulation.models import Fine, Loan

User = get_user_model()


def make_user(username, role="reader", **extra):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="Matkhau@12345", role=role, **extra
    )


class CirculationBase(APITestCase):
    def setUp(self):
        self.reader = make_user("docgia")
        self.reader2 = make_user("docgia2")
        self.librarian = make_user("thuthu", role="librarian")
        self.book = Book.objects.create(title="Clean Code", isbn="C-001", total_copies=2, available_copies=2)

    def borrow(self, reader=None, book=None):
        self.client.force_authenticate(self.librarian)
        return self.client.post(
            "/api/loans/",
            {"user": (reader or self.reader).id, "book": (book or self.book).id},
            format="json",
        )


class BorrowTests(CirculationBase):
    def test_borrow_decreases_stock_and_sets_due_date(self):
        res = self.borrow()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "borrowing")
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)
        loan = Loan.objects.get(pk=res.data["id"])
        self.assertEqual((loan.due_date - loan.borrowed_at).days, 14)

    def test_borrow_out_of_stock_returns_409(self):
        Book.objects.filter(pk=self.book.pk).update(available_copies=0)
        res = self.borrow()
        self.assertEqual(res.status_code, 409)
        self.assertEqual(Loan.objects.count(), 0)

    def test_borrow_limit_is_enforced(self):
        for i in range(5):
            b = Book.objects.create(title=f"Sách {i}", isbn=f"L-{i}", total_copies=1, available_copies=1)
            self.assertEqual(self.borrow(book=b).status_code, 201)
        extra = Book.objects.create(title="Sách thừa", isbn="L-X", total_copies=1, available_copies=1)
        res = self.borrow(book=extra)
        self.assertEqual(res.status_code, 400)
        extra.refresh_from_db()
        self.assertEqual(extra.available_copies, 1)

    def test_locked_reader_cannot_borrow(self):
        User.objects.filter(pk=self.reader.pk).update(is_active=False)
        self.assertEqual(self.borrow().status_code, 400)

    def test_only_readers_can_borrow(self):
        self.assertEqual(self.borrow(reader=self.librarian).status_code, 400)

    def test_unknown_book_returns_404(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.post("/api/loans/", {"user": self.reader.id, "book": 9999}, format="json")
        self.assertEqual(res.status_code, 404)

    def test_reader_cannot_create_loan(self):
        self.client.force_authenticate(self.reader)
        res = self.client.post("/api/loans/", {"user": self.reader.id, "book": self.book.id}, format="json")
        self.assertEqual(res.status_code, 403)


class ReturnTests(CirculationBase):
    def test_return_on_time_has_no_fine(self):
        loan_id = self.borrow().data["id"]
        res = self.client.post(f"/api/loans/{loan_id}/return/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "returned")
        self.assertEqual(Decimal(res.data["fine_amount"]), Decimal("0"))
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)
        self.assertFalse(Fine.objects.exists())

    def test_late_return_creates_fine(self):
        loan_id = self.borrow().data["id"]
        today = timezone.localdate()
        Loan.objects.filter(pk=loan_id).update(
            borrowed_at=today - timedelta(days=17), due_date=today - timedelta(days=3)
        )
        res = self.client.post(f"/api/loans/{loan_id}/return/")
        self.assertEqual(res.status_code, 200, res.data)
        fine = Fine.objects.get(loan_id=loan_id)
        self.assertEqual(fine.amount, Decimal("6000"))  # 3 ngày x 2.000 đồng
        self.assertEqual(Decimal(res.data["fine_amount"]), Decimal("6000"))

    def test_cannot_return_twice(self):
        loan_id = self.borrow().data["id"]
        self.client.post(f"/api/loans/{loan_id}/return/")
        res = self.client.post(f"/api/loans/{loan_id}/return/")
        self.assertEqual(res.status_code, 400)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)

    def test_reader_cannot_return(self):
        loan_id = self.borrow().data["id"]
        self.client.force_authenticate(self.reader)
        res = self.client.post(f"/api/loans/{loan_id}/return/")
        self.assertEqual(res.status_code, 403)


class RenewTests(CirculationBase):
    def test_reader_can_renew_once(self):
        loan_id = self.borrow().data["id"]
        old_due = Loan.objects.get(pk=loan_id).due_date
        self.client.force_authenticate(self.reader)
        res = self.client.post(f"/api/loans/{loan_id}/renew/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(Loan.objects.get(pk=loan_id).due_date, old_due + timedelta(days=7))
        res = self.client.post(f"/api/loans/{loan_id}/renew/")
        self.assertEqual(res.status_code, 400)

    def test_cannot_renew_overdue_loan(self):
        loan_id = self.borrow().data["id"]
        today = timezone.localdate()
        Loan.objects.filter(pk=loan_id).update(due_date=today - timedelta(days=1))
        self.client.force_authenticate(self.reader)
        res = self.client.post(f"/api/loans/{loan_id}/renew/")
        self.assertEqual(res.status_code, 400)

    def test_reader_cannot_renew_someone_elses_loan(self):
        loan_id = self.borrow().data["id"]
        self.client.force_authenticate(self.reader2)
        res = self.client.post(f"/api/loans/{loan_id}/renew/")
        self.assertEqual(res.status_code, 404)


class ListingAndStatsTests(CirculationBase):
    def test_reader_sees_only_own_loans(self):
        self.borrow(reader=self.reader)
        self.borrow(reader=self.reader2)
        self.client.force_authenticate(self.reader)
        res = self.client.get("/api/loans/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["username"], "docgia")

    def test_librarian_sees_all_loans(self):
        self.borrow(reader=self.reader)
        self.borrow(reader=self.reader2)
        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.get("/api/loans/").data["count"], 2)

    def test_overdue_loans_are_flagged_and_listed(self):
        loan_id = self.borrow().data["id"]
        today = timezone.localdate()
        Loan.objects.filter(pk=loan_id).update(due_date=today - timedelta(days=2))
        self.client.force_authenticate(self.librarian)
        res = self.client.get("/api/stats/overdue/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["status"], "overdue")
        self.assertEqual(res.data[0]["overdue_days"], 2)

    def test_top_books(self):
        other = Book.objects.create(title="Sách khác", isbn="O-1", total_copies=5, available_copies=5)
        self.borrow(reader=self.reader, book=self.book)
        self.borrow(reader=self.reader2, book=self.book)
        self.borrow(reader=self.reader, book=other)
        self.client.force_authenticate(self.librarian)
        res = self.client.get("/api/stats/top-books/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data[0]["title"], "Clean Code")
        self.assertEqual(res.data[0]["borrow_count"], 2)

    def test_stats_forbidden_for_reader(self):
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get("/api/stats/top-books/").status_code, 403)
        self.assertEqual(self.client.get("/api/stats/overdue/").status_code, 403)


class FineTests(CirculationBase):
    def make_fine(self):
        loan_id = self.borrow().data["id"]
        today = timezone.localdate()
        Loan.objects.filter(pk=loan_id).update(due_date=today - timedelta(days=1))
        self.client.post(f"/api/loans/{loan_id}/return/")
        return Fine.objects.get(loan_id=loan_id)

    def test_librarian_can_mark_fine_paid(self):
        fine = self.make_fine()
        res = self.client.post(f"/api/fines/{fine.id}/pay/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["is_paid"])
        self.assertEqual(self.client.post(f"/api/fines/{fine.id}/pay/").status_code, 400)

    def test_reader_sees_only_own_fines_and_cannot_pay(self):
        fine = self.make_fine()
        self.client.force_authenticate(self.reader2)
        self.assertEqual(self.client.get("/api/fines/").data["count"], 0)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get("/api/fines/").data["count"], 1)
        self.assertEqual(self.client.post(f"/api/fines/{fine.id}/pay/").status_code, 403)


class ServiceTests(CirculationBase):
    def test_refresh_overdue_updates_status(self):
        loan_id = self.borrow().data["id"]
        today = timezone.localdate()
        Loan.objects.filter(pk=loan_id).update(due_date=today - timedelta(days=1))
        self.assertEqual(services.refresh_overdue(), 1)
        self.assertEqual(Loan.objects.get(pk=loan_id).status, "overdue")
