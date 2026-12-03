from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Người dùng hệ thống, mở rộng từ mô hình mặc định của Django.

    Thêm trường `role` để phân quyền theo vai trò: Quản trị viên, Thủ thư, Độc giả.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Quản trị viên"
        LIBRARIAN = "librarian", "Thủ thư"
        READER = "reader", "Độc giả"

    email = models.EmailField("email", unique=True)
    full_name = models.CharField("họ và tên", max_length=150, blank=True)
    role = models.CharField("vai trò", max_length=20, choices=Role.choices, default=Role.READER)

    class Meta:
        verbose_name = "người dùng"
        verbose_name_plural = "người dùng"

    def save(self, *args, **kwargs):
        # Siêu người dùng (tạo bằng createsuperuser) luôn có vai trò quản trị viên.
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_staff_role(self):
        """True nếu là Thủ thư hoặc Quản trị viên."""
        return self.role in (self.Role.LIBRARIAN, self.Role.ADMIN)

    def __str__(self):
        return self.full_name or self.username
