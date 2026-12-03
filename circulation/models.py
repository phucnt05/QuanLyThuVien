from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.utils import timezone

from catalog.models import Book


class Loan(models.Model):
    """Phiếu mượn sách."""

    class Status(models.TextChoices):
        BORROWING = "borrowing", "Đang mượn"
        RETURNED = "returned", "Đã trả"
        OVERDUE = "overdue", "Quá hạn"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="độc giả",
        on_delete=models.PROTECT,
        related_name="loans",
    )
    book = models.ForeignKey(Book, verbose_name="sách", on_delete=models.PROTECT, related_name="loans")
    borrowed_at = models.DateField("ngày mượn")
    due_date = models.DateField("hạn trả")
    returned_at = models.DateField("ngày trả", null=True, blank=True)
    status = models.CharField("trạng thái", max_length=20, choices=Status.choices, default=Status.BORROWING)
    renew_count = models.PositiveSmallIntegerField("số lần gia hạn", default=0)

    class Meta:
        ordering = ["-id"]
        verbose_name = "phiếu mượn"
        verbose_name_plural = "phiếu mượn"

    @property
    def overdue_days(self):
        """Số ngày quá hạn (0 nếu chưa quá hạn). Nếu đã trả thì tính đến ngày trả."""
        end = self.returned_at or timezone.localdate()
        return max((end - self.due_date).days, 0)

    @property
    def fine_amount(self):
        """Tiền phạt của phiếu (0 nếu không có)."""
        try:
            return self.fine.amount
        except ObjectDoesNotExist:
            return Decimal("0")

    def __str__(self):
        return f"Phiếu #{self.pk}: {self.user} - {self.book}"


class Fine(models.Model):
    """Tiền phạt khi trả sách quá hạn (tối đa một bản ghi cho mỗi phiếu mượn)."""

    loan = models.OneToOneField(Loan, verbose_name="phiếu mượn", on_delete=models.CASCADE, related_name="fine")
    amount = models.DecimalField("số tiền", max_digits=10, decimal_places=2)
    reason = models.CharField("lý do", max_length=255)
    is_paid = models.BooleanField("đã thanh toán", default=False)

    class Meta:
        ordering = ["-id"]
        verbose_name = "tiền phạt"
        verbose_name_plural = "tiền phạt"

    def __str__(self):
        return f"Phạt phiếu #{self.loan_id}: {self.amount}"
