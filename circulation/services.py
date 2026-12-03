"""Nghiệp vụ mượn, trả, gia hạn, phạt, thống kê.

Các thao tác thay đổi số lượng sách được thực hiện trong giao dịch
(transaction.atomic) và khóa bản ghi (select_for_update) để tránh hai yêu cầu
đồng thời cùng mượn cuốn sách cuối cùng. Việc khóa hàng dựa trên InnoDB của MySQL.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F
from django.utils import timezone
from rest_framework.exceptions import NotFound

from catalog.models import Book
from config.exceptions import BusinessRuleError, ConflictError

from .models import Fine, Loan

ACTIVE_STATUSES = (Loan.Status.BORROWING, Loan.Status.OVERDUE)


def _cfg():
    return settings.LIBRARY


def refresh_overdue():
    """Đánh dấu 'quá hạn' cho các phiếu đang mượn đã quá hạn trả."""
    today = timezone.localdate()
    return Loan.objects.filter(status=Loan.Status.BORROWING, due_date__lt=today).update(status=Loan.Status.OVERDUE)


@transaction.atomic
def borrow_book(*, reader_id, book_id):
    """FR08 - Lập phiếu mượn sách."""
    User = get_user_model()
    cfg = _cfg()

    try:
        reader = User.objects.select_for_update().get(pk=reader_id)
    except User.DoesNotExist:
        raise NotFound("Không tìm thấy độc giả.")

    if reader.role != User.Role.READER:
        raise BusinessRuleError("Chỉ tài khoản độc giả mới được mượn sách.")
    if not reader.is_active:
        raise BusinessRuleError("Tài khoản độc giả đã bị khóa.")

    active = Loan.objects.filter(user=reader, status__in=ACTIVE_STATUSES).count()
    if active >= cfg["MAX_ACTIVE_LOANS"]:
        raise BusinessRuleError(f"Độc giả đã mượn tối đa {cfg['MAX_ACTIVE_LOANS']} cuốn.")

    try:
        book = Book.objects.select_for_update().get(pk=book_id)
    except Book.DoesNotExist:
        raise NotFound("Không tìm thấy sách.")

    if book.available_copies <= 0:
        raise ConflictError("Sách đã hết, không thể mượn.")

    today = timezone.localdate()
    loan = Loan.objects.create(
        user=reader,
        book=book,
        borrowed_at=today,
        due_date=today + timedelta(days=cfg["LOAN_DAYS"]),
    )
    Book.objects.filter(pk=book.pk).update(available_copies=F("available_copies") - 1)
    return loan


@transaction.atomic
def return_book(*, loan_id):
    """FR09, FR12 - Ghi nhận trả sách và tính phạt nếu quá hạn."""
    try:
        loan = Loan.objects.select_for_update().get(pk=loan_id)
    except Loan.DoesNotExist:
        raise NotFound("Không tìm thấy phiếu mượn.")

    if loan.status == Loan.Status.RETURNED:
        raise BusinessRuleError("Phiếu mượn này đã được trả trước đó.")

    # Khóa bản ghi sách trước khi tăng số lượng còn.
    Book.objects.select_for_update().get(pk=loan.book_id)

    today = timezone.localdate()
    loan.returned_at = today
    loan.status = Loan.Status.RETURNED
    loan.save(update_fields=["returned_at", "status"])
    Book.objects.filter(pk=loan.book_id).update(available_copies=F("available_copies") + 1)

    late_days = (today - loan.due_date).days
    if late_days > 0:
        amount = Decimal(late_days) * Decimal(_cfg()["FINE_PER_DAY"])
        Fine.objects.create(loan=loan, amount=amount, reason=f"Trả quá hạn {late_days} ngày")

    return loan


@transaction.atomic
def renew_loan(*, loan_id):
    """FR11 - Gia hạn phiếu mượn (chỉ khi đang mượn, chưa quá hạn, chưa hết số lần gia hạn)."""
    cfg = _cfg()
    try:
        loan = Loan.objects.select_for_update().get(pk=loan_id)
    except Loan.DoesNotExist:
        raise NotFound("Không tìm thấy phiếu mượn.")

    today = timezone.localdate()
    if loan.status == Loan.Status.RETURNED:
        raise BusinessRuleError("Phiếu mượn đã được trả, không thể gia hạn.")
    if loan.status == Loan.Status.OVERDUE or loan.due_date < today:
        raise BusinessRuleError("Phiếu mượn đã quá hạn, không thể gia hạn.")
    if loan.renew_count >= cfg["MAX_RENEWALS"]:
        raise BusinessRuleError(f"Phiếu mượn chỉ được gia hạn tối đa {cfg['MAX_RENEWALS']} lần.")

    loan.due_date = loan.due_date + timedelta(days=cfg["RENEW_DAYS"])
    loan.renew_count += 1
    loan.save(update_fields=["due_date", "renew_count"])
    return loan


def top_books(limit=10):
    """FR13 - Sách được mượn nhiều nhất."""
    return (
        Book.objects.annotate(borrow_count=Count("loans"))
        .filter(borrow_count__gt=0)
        .order_by("-borrow_count", "title")[:limit]
    )


def overdue_loans():
    """FR13 - Danh sách phiếu quá hạn."""
    refresh_overdue()
    return Loan.objects.filter(status=Loan.Status.OVERDUE).select_related("user", "book", "fine")
