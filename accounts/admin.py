from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from .models import User


class CustomUserCreationForm(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User
        fields = ("username", "email", "full_name", "role")


class CustomUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    # Mô hình người dùng tùy chỉnh nên phải khai báo lại form cho trang quản trị.
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Thông tin thư viện", {"fields": ("full_name", "role")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Thông tin thư viện", {"fields": ("email", "full_name", "role")}),
    )
    list_display = ("username", "full_name", "email", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("username", "full_name", "email")
