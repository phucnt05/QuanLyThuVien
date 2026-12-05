from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Author, Book, Category
from circulation import services
from circulation.models import Fine, Loan

User = get_user_model()
PASSWORD = "Matkhau@12345"


class PortalTestCase(TestCase):
    def setUp(self):
        self.reader = User.objects.create_user(
            "docgia", email="docgia@example.com", password=PASSWORD, role="reader", full_name="Độc Giả Một")
        self.other = User.objects.create_user(
            "docgia2", email="docgia2@example.com", password=PASSWORD, role="reader")
        self.librarian = User.objects.create_user(
            "thuthu", email="thuthu@example.com", password=PASSWORD, role="librarian")
        self.cat = Category.objects.create(name="Công nghệ thông tin")
        self.author = Author.objects.create(full_name="Robert C. Martin")
        self.book = Book.objects.create(
            title="Clean Code", isbn="111", publish_year=2008, total_copies=2, available_copies=2,
            category=self.cat, doc_type="textbook", publisher="Prentice Hall")
        self.book.authors.add(self.author)
        self.book2 = Book.objects.create(title="Mắt biếc", isbn="222", publish_year=1990, total_copies=1, available_copies=1)

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)


class PublicPagesTests(PortalTestCase):
    def test_public_pages_ok(self):
        for name in ("portal:home", "portal:search", "portal:about", "portal:login", "portal:register"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_book_detail(self):
        response = self.client.get(reverse("portal:book_detail", args=[self.book.pk]))
        self.assertContains(response, "Clean Code")
        self.assertContains(response, "Robert C. Martin")

    def test_book_detail_not_found(self):
        self.assertEqual(self.client.get(reverse("portal:book_detail", args=[9999])).status_code, 404)


class SearchTests(PortalTestCase):
    def titles(self, **params):
        response = self.client.get(reverse("portal:search"), params)
        self.assertEqual(response.status_code, 200)
        return [book.title for book in response.context["page_obj"]]

    def test_basic_by_title_author_isbn(self):
        self.assertEqual(self.titles(q="clean"), ["Clean Code"])
        self.assertEqual(self.titles(q="martin"), ["Clean Code"])
        self.assertEqual(self.titles(q="222"), ["Mắt biếc"])

    def test_basic_all_terms_must_match(self):
        self.assertEqual(self.titles(q="clean martin"), ["Clean Code"])
        self.assertEqual(self.titles(q="clean xyz"), [])

    def test_advanced_filters(self):
        self.assertEqual(self.titles(doc_type="textbook"), ["Clean Code"])
        self.assertEqual(self.titles(category=self.cat.pk), ["Clean Code"])
        self.assertEqual(self.titles(year_from=1980, year_to=2000), ["Mắt biếc"])

    def test_advanced_match_all_and_any(self):
        self.assertEqual(self.titles(title="clean", author="nguyen", match="all"), [])
        self.assertEqual(self.titles(title="clean", author="nguyen", match="any"), ["Clean Code"])

    def test_available_only(self):
        Book.objects.filter(pk=self.book2.pk).update(available_copies=0)
        self.assertEqual(self.titles(available_only="on"), ["Clean Code"])

    def test_sort_newest(self):
        self.assertEqual(self.titles(sort="newest")[0], "Mắt biếc")

    def test_invalid_year_range_shows_error(self):
        response = self.client.get(reverse("portal:search"), {"year_from": 2020, "year_to": 2000})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["count"], 0)


class AccountTests(PortalTestCase):
    def test_account_requires_login(self):
        response = self.client.get(reverse("portal:account"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("portal:login"), response["Location"])

    def test_register_creates_reader_and_logs_in(self):
        response = self.client.post(reverse("portal:register"), {
            "username": "moi", "full_name": "Người Mới", "email": "moi@example.com",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("portal:account"))
        user = User.objects.get(username="moi")
        self.assertEqual(user.role, "reader")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_register_password_mismatch(self):
        response = self.client.post(reverse("portal:register"), {
            "username": "moi", "full_name": "Người Mới", "email": "moi@example.com",
            "password1": PASSWORD, "password2": "khac",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="moi").exists())

    def test_login_redirects_by_role(self):
        response = self.client.post(reverse("portal:login"), {"username": "thuthu", "password": PASSWORD})
        self.assertRedirects(response, reverse("portal:staff_dashboard"))
        self.client.logout()
        response = self.client.post(reverse("portal:login"), {"username": "docgia", "password": PASSWORD})
        self.assertRedirects(response, reverse("portal:home"))

    def test_locked_account_cannot_login(self):
        self.reader.is_active = False
        self.reader.save()
        response = self.client.post(reverse("portal:login"), {"username": "docgia", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_account_page_lists_loans(self):
        services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        self.login(self.reader)
        response = self.client.get(reverse("portal:account"))
        self.assertContains(response, "Clean Code")
        self.assertEqual(len(response.context["active"]), 1)

    def test_renew_once_then_refused(self):
        loan = services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        old_due = loan.due_date
        self.login(self.reader)
        self.client.post(reverse("portal:renew", args=[loan.pk]))
        loan.refresh_from_db()
        self.assertEqual(loan.due_date, old_due + timedelta(days=7))
        self.assertEqual(loan.renew_count, 1)
        self.client.post(reverse("portal:renew", args=[loan.pk]))
        loan.refresh_from_db()
        self.assertEqual(loan.renew_count, 1)

    def test_cannot_renew_other_readers_loan(self):
        loan = services.borrow_book(reader_id=self.other.pk, book_id=self.book.pk)
        self.login(self.reader)
        response = self.client.post(reverse("portal:renew", args=[loan.pk]))
        self.assertEqual(response.status_code, 404)

    def test_profile_update(self):
        self.login(self.reader)
        self.client.post(reverse("portal:account"), {"p-full_name": "Tên Mới", "p-email": "docgia@example.com"})
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.full_name, "Tên Mới")


class StaffAccessTests(PortalTestCase):
    URLS = ("portal:staff_dashboard", "portal:staff_desk", "portal:staff_books", "portal:staff_the_loai",
            "portal:staff_tac_gia", "portal:staff_readers", "portal:staff_fines")

    def test_anonymous_redirected_to_login(self):
        for name in self.URLS:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)

    def test_reader_forbidden(self):
        self.login(self.reader)
        for name in self.URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_librarian_can_open_all_pages(self):
        self.login(self.librarian)
        for name in self.URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class StaffBookTests(PortalTestCase):
    def book_data(self, **overrides):
        data = {
            "title": "Sách mới", "isbn": "999", "authors": [self.author.pk], "category": self.cat.pk,
            "doc_type": "book", "publisher": "NXB", "publish_year": 2020, "total_copies": 3,
            "shelf_location": "A1", "description": "Mô tả",
        }
        data.update(overrides)
        return data

    def test_create_book_sets_available_equal_total(self):
        self.login(self.librarian)
        response = self.client.post(reverse("portal:staff_book_create"), self.book_data())
        self.assertRedirects(response, reverse("portal:staff_books"))
        book = Book.objects.get(isbn="999")
        self.assertEqual((book.total_copies, book.available_copies), (3, 3))
        self.assertEqual(list(book.authors.all()), [self.author])

    def test_duplicate_isbn_rejected(self):
        self.login(self.librarian)
        response = self.client.post(reverse("portal:staff_book_create"), self.book_data(isbn="111"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Book.objects.filter(isbn="111").count(), 1)

    def test_edit_keeps_borrowed_count(self):
        services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)  # còn 1/2
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_book_edit", args=[self.book.pk]),
                         self.book_data(title="Clean Code", isbn="111", total_copies=5))
        self.book.refresh_from_db()
        self.assertEqual((self.book.total_copies, self.book.available_copies), (5, 4))

    def test_edit_total_below_borrowed_rejected(self):
        services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        services.borrow_book(reader_id=self.other.pk, book_id=self.book.pk)  # 2/2 đang mượn
        self.login(self.librarian)
        response = self.client.post(reverse("portal:staff_book_edit", args=[self.book.pk]),
                                    self.book_data(title="Clean Code", isbn="111", total_copies=1))
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.total_copies, 2)

    def test_delete_book_with_loans_is_protected(self):
        services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_book_delete", args=[self.book.pk]))
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    def test_delete_book_without_loans(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_book_delete", args=[self.book2.pk]))
        self.assertFalse(Book.objects.filter(pk=self.book2.pk).exists())

    def test_delete_requires_post(self):
        self.login(self.librarian)
        response = self.client.get(reverse("portal:staff_book_delete", args=[self.book2.pk]))
        self.assertEqual(response.status_code, 405)


class StaffTaxonomyTests(PortalTestCase):
    def test_add_edit_delete_category(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_the_loai"), {"name": "Khoa học", "description": ""})
        category = Category.objects.get(name="Khoa học")
        self.client.post(reverse("portal:staff_the_loai"), {"id": category.pk, "name": "Khoa học tự nhiên", "description": ""})
        category.refresh_from_db()
        self.assertEqual(category.name, "Khoa học tự nhiên")
        self.client.post(reverse("portal:staff_the_loai_delete", args=[category.pk]))
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())

    def test_deleting_category_keeps_books(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_the_loai_delete", args=[self.cat.pk]))
        self.book.refresh_from_db()
        self.assertIsNone(self.book.category)

    def test_add_author(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_tac_gia"), {"full_name": "Tô Hoài", "biography": ""})
        self.assertTrue(Author.objects.filter(full_name="Tô Hoài").exists())


class StaffDeskTests(PortalTestCase):
    def test_borrow_at_desk(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_desk"), {"reader": "docgia", "isbn": "111"})
        loan = Loan.objects.get(user=self.reader, book=self.book)
        self.assertEqual(loan.status, Loan.Status.BORROWING)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

    def test_borrow_unknown_reader_shows_error(self):
        self.login(self.librarian)
        response = self.client.post(reverse("portal:staff_desk"), {"reader": "khongco", "isbn": "111"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Loan.objects.exists())

    def test_borrow_out_of_stock_is_refused(self):
        services.borrow_book(reader_id=self.other.pk, book_id=self.book2.pk)  # book2 chỉ có 1 bản
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_desk"), {"reader": "docgia", "isbn": "222"})
        self.assertFalse(Loan.objects.filter(user=self.reader).exists())

    def test_return_and_renew_at_desk(self):
        loan = services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_loan_renew", args=[loan.pk]))
        loan.refresh_from_db()
        self.assertEqual(loan.renew_count, 1)
        self.client.post(reverse("portal:staff_loan_return", args=[loan.pk]))
        loan.refresh_from_db()
        self.assertEqual(loan.status, Loan.Status.RETURNED)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)

    def test_overdue_return_creates_fine_and_can_be_paid(self):
        today = timezone.localdate()
        loan = Loan.objects.create(user=self.reader, book=self.book, borrowed_at=today - timedelta(days=20),
                                   due_date=today - timedelta(days=6), status=Loan.Status.OVERDUE)
        Book.objects.filter(pk=self.book.pk).update(available_copies=1)
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_loan_return", args=[loan.pk]))
        fine = Fine.objects.get(loan=loan)
        self.assertEqual(int(fine.amount), 12000)
        self.client.post(reverse("portal:staff_fine_pay", args=[fine.pk]))
        fine.refresh_from_db()
        self.assertTrue(fine.is_paid)

    def test_desk_filters(self):
        services.borrow_book(reader_id=self.reader.pk, book_id=self.book.pk)
        self.login(self.librarian)
        for status in ("active", "overdue", "returned", "all"):
            response = self.client.get(reverse("portal:staff_desk"), {"status": status, "q": "clean"})
            self.assertEqual(response.status_code, 200, status)


class StaffReaderTests(PortalTestCase):
    def test_create_reader(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_reader_create"), {
            "username": "moi", "full_name": "Người Mới", "email": "moi@example.com",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertEqual(User.objects.get(username="moi").role, "reader")

    def test_toggle_lock(self):
        self.login(self.librarian)
        self.client.post(reverse("portal:staff_reader_toggle", args=[self.reader.pk]))
        self.reader.refresh_from_db()
        self.assertFalse(self.reader.is_active)

    def test_cannot_toggle_librarian_via_reader_url(self):
        self.login(self.librarian)
        response = self.client.post(reverse("portal:staff_reader_toggle", args=[self.librarian.pk]))
        self.assertEqual(response.status_code, 404)

    def test_reader_detail_and_list(self):
        self.login(self.librarian)
        self.assertEqual(self.client.get(reverse("portal:staff_reader_detail", args=[self.reader.pk])).status_code, 200)
        self.assertContains(self.client.get(reverse("portal:staff_readers"), {"q": "docgia2"}), "docgia2")


class StaffUserManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("quantri", email="quantri@example.com", role=User.Role.ADMIN)
        cls.librarian = User.objects.create_user("thuthu", email="thuthu@example.com", role=User.Role.LIBRARIAN)
        cls.reader = User.objects.create_user("docgia", email="docgia@example.com")

    def test_admin_can_create_user_with_selected_role(self):
        self.client.force_login(self.admin)
        url = reverse("portal:staff_user_create")
        user_list = reverse("portal:staff_users")
        self.assertContains(self.client.get(user_list), url)
        self.assertContains(self.client.get(url), 'name="role"')
        response = self.client.post(url, {
            "username": "moi", "full_name": "Người Mới", "email": "moi@example.com",
            "password1": PASSWORD, "password2": PASSWORD, "role": User.Role.ADMIN,
            "is_staff": True, "is_superuser": True,
        })
        self.assertRedirects(response, user_list)
        user = User.objects.get(username="moi")
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_admin_can_grant_and_revoke_role(self):
        self.client.force_login(self.admin)
        url = reverse("portal:staff_user_role_edit", args=[self.reader.pk])
        user_list = reverse("portal:staff_users")
        self.assertContains(self.client.get(user_list, {"q": self.reader.email}), url)
        self.assertContains(self.client.get(url), 'name="role"')

        response = self.client.post(url, {"role": "invalid"})
        self.assertTrue(response.context["form"].has_error("role", "invalid_choice"))
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.role, User.Role.READER)

        for role in (User.Role.LIBRARIAN, User.Role.ADMIN, User.Role.READER):
            with self.subTest(role=role):
                self.assertRedirects(self.client.post(url, {"role": role}), user_list)
                self.reader.refresh_from_db()
                self.assertEqual(self.reader.role, role)

    def test_only_admin_can_manage_users(self):
        urls = (
            reverse("portal:staff_users"),
            reverse("portal:staff_user_create"),
            reverse("portal:staff_user_role_edit", args=[self.reader.pk]),
        )
        for url in urls:
            self.assertRedirects(self.client.get(url), f"{reverse('portal:login')}?next={url}")
        for user in (self.librarian, self.reader):
            self.client.force_login(user)
            for url in urls:
                with self.subTest(user=user, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
                    self.assertEqual(self.client.post(url, {"role": User.Role.ADMIN}).status_code, 403)

        self.reader.refresh_from_db()
        self.assertEqual(self.reader.role, User.Role.READER)

    def test_admin_cannot_change_django_superuser_role(self):
        superuser = User.objects.create_superuser("root", email="root@example.com")
        self.client.force_login(self.admin)
        url = reverse("portal:staff_user_role_edit", args=[superuser.pk])
        self.assertNotContains(self.client.get(reverse("portal:staff_users")), url)
        self.assertEqual(self.client.post(url, {"role": User.Role.READER}).status_code, 404)
        superuser.refresh_from_db()
        self.assertEqual(superuser.role, User.Role.ADMIN)

    def test_admin_who_changes_own_role_can_reach_account_page(self):
        self.client.force_login(self.admin)
        url = reverse("portal:staff_user_role_edit", args=[self.admin.pk])
        response = self.client.post(url, {"role": User.Role.READER})
        self.assertRedirects(response, reverse("portal:account"))
        self.assertEqual(self.client.get(reverse("portal:staff_users")).status_code, 403)


class CatalogApiFieldsTests(PortalTestCase):
    def test_new_book_fields_exposed_in_api(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(self.librarian)
        data = client.get(f"/api/books/{self.book.pk}/").json()
        self.assertEqual(data["doc_type"], "textbook")
        self.assertEqual(data["publisher"], "Prentice Hall")
