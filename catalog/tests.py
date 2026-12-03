from datetime import date

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from catalog.models import Author, Book, Category
from circulation.models import Loan

User = get_user_model()


def make_user(username, role="reader"):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="Matkhau@12345", role=role
    )


class BookApiTests(APITestCase):
    def setUp(self):
        self.reader = make_user("docgia")
        self.librarian = make_user("thuthu", role="librarian")
        self.cat_it = Category.objects.create(name="Công nghệ thông tin")
        self.cat_lit = Category.objects.create(name="Văn học")
        self.author = Author.objects.create(full_name="Robert C. Martin")
        self.book_it = Book.objects.create(
            title="Clean Code", isbn="TEST-001", category=self.cat_it, total_copies=3, available_copies=3
        )
        self.book_it.authors.add(self.author)
        self.book_lit = Book.objects.create(
            title="Mắt biếc", isbn="TEST-002", category=self.cat_lit, total_copies=1, available_copies=0
        )

    def test_anonymous_can_list_books(self):
        res = self.client.get("/api/books/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 2)

    def test_search_by_title_and_author(self):
        res = self.client.get("/api/books/", {"search": "clean"})
        self.assertEqual(res.data["count"], 1)
        res = self.client.get("/api/books/", {"search": "Martin"})
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["title"], "Clean Code")

    def test_filter_by_category_and_available(self):
        res = self.client.get("/api/books/", {"category": self.cat_lit.id})
        self.assertEqual(res.data["count"], 1)
        res = self.client.get("/api/books/", {"available": "true"})
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["title"], "Clean Code")

    def test_pagination(self):
        for i in range(12):
            Book.objects.create(title=f"Sách {i:02d}", isbn=f"P-{i}", total_copies=1, available_copies=1)
        res = self.client.get("/api/books/")
        self.assertEqual(res.data["count"], 14)
        self.assertEqual(len(res.data["results"]), 10)
        self.assertIsNotNone(res.data["next"])

    def test_reader_cannot_create_book(self):
        self.client.force_authenticate(self.reader)
        res = self.client.post("/api/books/", {"title": "X", "isbn": "X-1"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_anonymous_cannot_create_book(self):
        res = self.client.post("/api/books/", {"title": "X", "isbn": "X-1"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_librarian_creates_book_available_defaults_to_total(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.post(
            "/api/books/",
            {
                "title": "Sapiens",
                "isbn": "TEST-003",
                "publish_year": 2011,
                "total_copies": 4,
                "category": self.cat_it.id,
                "authors": [self.author.id],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["available_copies"], 4)
        self.assertEqual(res.data["category_name"], "Công nghệ thông tin")
        self.assertEqual(res.data["author_names"], ["Robert C. Martin"])

    def test_duplicate_isbn_rejected(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.post("/api/books/", {"title": "Y", "isbn": "TEST-001"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_update_total_keeps_borrowed_count(self):
        # Clean Code: tổng 3, còn 2 => đang mượn 1. Tăng tổng lên 5 => còn 4.
        Book.objects.filter(pk=self.book_it.pk).update(available_copies=2)
        self.client.force_authenticate(self.librarian)
        res = self.client.patch(f"/api/books/{self.book_it.id}/", {"total_copies": 5}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["available_copies"], 4)

    def test_cannot_reduce_total_below_borrowed(self):
        Book.objects.filter(pk=self.book_it.pk).update(available_copies=1)  # đang mượn 2
        self.client.force_authenticate(self.librarian)
        res = self.client.patch(f"/api/books/{self.book_it.id}/", {"total_copies": 1}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_delete_book_with_loans_returns_409(self):
        Loan.objects.create(
            user=self.reader, book=self.book_it, borrowed_at=date(2026, 11, 1), due_date=date(2026, 11, 15)
        )
        self.client.force_authenticate(self.librarian)
        res = self.client.delete(f"/api/books/{self.book_it.id}/")
        self.assertEqual(res.status_code, 409)

    def test_delete_book_without_loans(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.delete(f"/api/books/{self.book_lit.id}/")
        self.assertEqual(res.status_code, 204)


class CategoryAuthorApiTests(APITestCase):
    def test_librarian_crud_category_and_author(self):
        librarian = make_user("thuthu", role="librarian")
        self.client.force_authenticate(librarian)
        res = self.client.post("/api/categories/", {"name": "Khoa học"}, format="json")
        self.assertEqual(res.status_code, 201)
        cat_id = res.data["id"]
        res = self.client.patch(f"/api/categories/{cat_id}/", {"description": "Sách khoa học"}, format="json")
        self.assertEqual(res.status_code, 200)
        res = self.client.post("/api/authors/", {"full_name": "Yuval Noah Harari"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(self.client.delete(f"/api/categories/{cat_id}/").status_code, 204)
