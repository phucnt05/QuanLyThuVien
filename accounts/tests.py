from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

User = get_user_model()


def make_user(username, role="reader", **extra):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="Matkhau@12345",
        role=role,
        **extra,
    )


class AuthTests(APITestCase):
    def test_register_creates_reader(self):
        res = self.client.post(
            "/api/auth/register/",
            {"username": "docgia", "password": "Matkhau@12345", "email": "a@example.com", "full_name": "Độc Giả"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(User.objects.get(username="docgia").role, "reader")
        self.assertNotIn("password", res.data)

    def test_register_rejects_weak_password(self):
        res = self.client.post(
            "/api/auth/register/",
            {"username": "x", "password": "123", "email": "x@example.com"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_login_returns_token_and_me_works(self):
        make_user("docgia")
        res = self.client.post("/api/auth/login/", {"username": "docgia", "password": "Matkhau@12345"}, format="json")
        self.assertEqual(res.status_code, 200)
        token = res.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "docgia")

    def test_login_wrong_password(self):
        make_user("docgia")
        res = self.client.post("/api/auth/login/", {"username": "docgia", "password": "sai"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_me_requires_login(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_logout_removes_token(self):
        make_user("docgia")
        res = self.client.post("/api/auth/login/", {"username": "docgia", "password": "Matkhau@12345"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {res.data['token']}")
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)


class UserManagementTests(APITestCase):
    def setUp(self):
        self.reader = make_user("docgia")
        self.librarian = make_user("thuthu", role="librarian")
        self.admin = make_user("quantri", role="admin")

    def test_reader_cannot_list_users(self):
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)

    def test_librarian_can_list_and_lock_reader(self):
        self.client.force_authenticate(self.librarian)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)
        res = self.client.patch(f"/api/users/{self.reader.id}/", {"is_active": False}, format="json")
        self.assertEqual(res.status_code, 200)
        self.reader.refresh_from_db()
        self.assertFalse(self.reader.is_active)

    def test_librarian_cannot_change_role(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.patch(f"/api/users/{self.reader.id}/", {"role": "librarian"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_librarian_cannot_edit_admin(self):
        self.client.force_authenticate(self.librarian)
        res = self.client.patch(f"/api/users/{self.admin.id}/", {"full_name": "X"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_admin_can_change_role(self):
        self.client.force_authenticate(self.admin)
        res = self.client.patch(f"/api/users/{self.reader.id}/", {"role": "librarian"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.reader.refresh_from_db()
        self.assertEqual(self.reader.role, "librarian")


class DjangoAdminUserTests(TestCase):
    def test_admin_add_user_form_renders_and_saves_role_and_password(self):
        admin = make_user("quantri", is_staff=True, is_superuser=True)
        self.client.force_login(admin)
        url = reverse("admin:accounts_user_add")

        self.assertContains(self.client.get(url), 'name="usable_password"')
        response = self.client.post(url, {
            "username": "thuthu",
            "email": "thuthu@example.com",
            "full_name": "Thủ thư mới",
            "role": User.Role.LIBRARIAN,
            "usable_password": "true",
            "password1": "Matkhau@12345",
            "password2": "Matkhau@12345",
        })

        user = User.objects.get(username="thuthu")
        self.assertRedirects(response, reverse("admin:accounts_user_change", args=[user.pk]))
        self.assertEqual(user.role, User.Role.LIBRARIAN)
        self.assertTrue(user.check_password("Matkhau@12345"))
