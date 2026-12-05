"""Cổng thủ thư: bảng điều khiển, quản lý sách, thể loại, tác giả, độc giả, mượn trả, tiền phạt."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework.exceptions import APIException

from catalog.models import Author, Book, Category
from circulation import services
from circulation.models import Fine, Loan

from .decorators import admin_required, staff_required
from .forms import (
    AccountCreationForm,
    AuthorForm,
    BookForm,
    BorrowForm,
    CategoryForm,
    RegisterForm,
    UserRoleForm,
)
from .search import search_books
from .views_reader import error_text

User = get_user_model()
STAFF_PAGE_SIZE = 15


def _paginate(request, queryset, size=STAFF_PAGE_SIZE):
    return Paginator(queryset, size).get_page(request.GET.get("page"))


# ---------------------------------------------------------------------------
# Bảng điều khiển
# ---------------------------------------------------------------------------
@staff_required
def dashboard(request):
    services.refresh_overdue()
    book_totals = Book.objects.aggregate(titles=Count("id"), copies=Sum("total_copies"), available=Sum("available_copies"))
    stats = {
        "titles": book_totals["titles"] or 0,
        "copies": book_totals["copies"] or 0,
        "available": book_totals["available"] or 0,
        "borrowing": Loan.objects.filter(status__in=services.ACTIVE_STATUSES).count(),
        "overdue": Loan.objects.filter(status=Loan.Status.OVERDUE).count(),
        "readers": User.objects.filter(role=User.Role.READER, is_active=True).count(),
        "unpaid": Fine.objects.filter(is_paid=False).aggregate(total=Sum("amount"))["total"] or 0,
    }
    return render(request, "portal/staff/dashboard.html", {
        "stats": stats,
        "recent": Loan.objects.select_related("user", "book")[:8],
        "overdue": services.overdue_loans()[:8],
        "top": services.top_books(5),
    })


# ---------------------------------------------------------------------------
# Sách
# ---------------------------------------------------------------------------
@staff_required
def book_list(request):
    q = request.GET.get("q", "").strip()
    queryset = search_books({"q": q, "sort": "newest" if not q else "title"})
    return render(request, "portal/staff/book_list.html", {"page_obj": _paginate(request, queryset), "q": q})


@staff_required
def book_form(request, pk=None):
    instance = get_object_or_404(Book, pk=pk) if pk else None
    form = BookForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        book = form.save()
        messages.success(request, f"Đã {'cập nhật' if instance else 'thêm'} sách “{book.title}”.")
        return redirect("portal:staff_books")
    return render(request, "portal/staff/book_form.html", {"form": form, "book": instance})


@staff_required
@require_POST
def book_delete(request, pk):
    book = get_object_or_404(Book, pk=pk)
    try:
        book.delete()
    except ProtectedError:
        messages.error(request, f"Không thể xóa “{book.title}” vì sách đã có phiếu mượn. Hãy giữ lại để bảo toàn lịch sử mượn trả.")
    else:
        messages.success(request, f"Đã xóa sách “{book.title}”.")
    return redirect("portal:staff_books")


# ---------------------------------------------------------------------------
# Thể loại và tác giả (cùng một khuôn)
# ---------------------------------------------------------------------------
TAXONOMY = {
    "the-loai": {"model": Category, "form": CategoryForm, "title": "Thể loại", "name_field": "name"},
    "tac-gia": {"model": Author, "form": AuthorForm, "title": "Tác giả", "name_field": "full_name"},
}


def _taxonomy_config(kind):
    config = TAXONOMY.get(kind)
    if config is None:
        raise Http404
    return config


@staff_required
def taxonomy(request, kind):
    config = _taxonomy_config(kind)
    model = config["model"]
    edit_id = request.POST.get("id") or request.GET.get("sua")
    instance = None
    if edit_id:
        if not str(edit_id).isdigit():
            raise Http404
        instance = get_object_or_404(model, pk=edit_id)

    form = config["form"](request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"Đã {'cập nhật' if instance else 'thêm'} {config['title'].lower()} “{obj}”.")
        return redirect("portal:staff_" + kind.replace("-", "_"))

    items = model.objects.annotate(book_count=Count("books")).order_by(config["name_field"])
    return render(request, "portal/staff/taxonomy.html", {
        "kind": kind, "config": config, "form": form, "editing": instance,
        "page_obj": _paginate(request, items, 20),
    })


@staff_required
@require_POST
def taxonomy_delete(request, kind, pk):
    config = _taxonomy_config(kind)
    obj = get_object_or_404(config["model"], pk=pk)
    label = str(obj)
    try:
        obj.delete()
    except ProtectedError:
        messages.error(request, f"Không thể xóa “{label}” vì đang được sử dụng.")
    else:
        messages.success(request, f"Đã xóa {config['title'].lower()} “{label}”. Sách thuộc mục này được giữ lại.")
    return redirect("portal:staff_" + kind.replace("-", "_"))


# ---------------------------------------------------------------------------
# Độc giả
# ---------------------------------------------------------------------------
@staff_required
def reader_list(request):
    q = request.GET.get("q", "").strip()
    readers = User.objects.filter(role=User.Role.READER).annotate(
        active_loans=Count("loans", filter=Q(loans__status__in=services.ACTIVE_STATUSES))
    )
    if q:
        readers = readers.filter(Q(username__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q))
    return render(request, "portal/staff/reader_list.html", {
        "page_obj": _paginate(request, readers.order_by("username")), "q": q,
    })


@staff_required
def reader_create(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Đã tạo tài khoản độc giả “{user.username}”.")
        return redirect("portal:staff_reader_detail", pk=user.pk)
    return render(request, "portal/staff/reader_form.html", {"form": form})


@staff_required
def reader_detail(request, pk):
    services.refresh_overdue()
    reader = get_object_or_404(User, pk=pk, role=User.Role.READER)
    loans = Loan.objects.filter(user=reader).select_related("book", "fine")
    fines = Fine.objects.filter(loan__user=reader).select_related("loan__book")
    return render(request, "portal/staff/reader_detail.html", {
        "reader": reader, "loans": loans, "fines": fines,
        "unpaid_total": sum((f.amount for f in fines if not f.is_paid), 0),
    })


@staff_required
@require_POST
def reader_toggle(request, pk):
    reader = get_object_or_404(User, pk=pk, role=User.Role.READER)
    reader.is_active = not reader.is_active
    reader.save(update_fields=["is_active"])
    messages.success(request, f"Đã {'mở khóa' if reader.is_active else 'khóa'} tài khoản “{reader.username}”.")
    return redirect("portal:staff_reader_detail", pk=reader.pk)


@admin_required
def user_list(request):
    q = request.GET.get("q", "").strip()
    users = User.objects.order_by("username")
    if q:
        users = users.filter(Q(username__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q))
    return render(request, "portal/staff/user_list.html", {
        "page_obj": _paginate(request, users), "q": q,
    })


@admin_required
def user_create(request):
    data = request.POST if request.method == "POST" else None
    form = AccountCreationForm(data)
    if form.is_valid():
        user = form.save()
        messages.success(request, f"Đã tạo tài khoản “{user.username}” với vai trò {user.get_role_display()}.")
        return redirect("portal:staff_users")
    return render(request, "portal/staff/user_form.html", {"form": form})


@admin_required
def user_role_edit(request, pk):
    editable_users = User.objects.filter(is_superuser=False)
    user = get_object_or_404(editable_users, pk=pk)
    data = request.POST if request.method == "POST" else None
    form = UserRoleForm(data, initial={"role": user.role})
    if form.is_valid():
        role = User.Role(form.cleaned_data["role"])
        if not editable_users.filter(pk=pk).update(role=role):
            raise Http404
        messages.success(request, f"Đã cập nhật vai trò của “{user.username}” thành {role.label}.")
        if user.pk == request.user.pk and role != User.Role.ADMIN:
            return redirect("portal:account")
        return redirect("portal:staff_users")
    return render(request, "portal/staff/user_form.html", {"form": form, "editing": user})


# ---------------------------------------------------------------------------
# Quầy mượn trả
# ---------------------------------------------------------------------------
@staff_required
def desk(request):
    form = BorrowForm(request.POST or None) if request.method == "POST" else BorrowForm()
    if request.method == "POST" and form.is_valid():
        reader, book = form.cleaned_data["reader"], form.cleaned_data["isbn"]
        try:
            loan = services.borrow_book(reader_id=reader.pk, book_id=book.pk)
        except APIException as exc:
            messages.error(request, error_text(exc))
        else:
            messages.success(
                request,
                f"Đã cho {reader} mượn “{book.title}”. Hạn trả: {loan.due_date:%d/%m/%Y}.",
            )
            return redirect("portal:staff_desk")

    services.refresh_overdue()
    status = request.GET.get("status", "active")
    q = request.GET.get("q", "").strip()
    loans = Loan.objects.select_related("user", "book", "fine")
    if status == "active":
        loans = loans.filter(status__in=services.ACTIVE_STATUSES)
    elif status in (Loan.Status.BORROWING, Loan.Status.OVERDUE, Loan.Status.RETURNED):
        loans = loans.filter(status=status)
    if q:
        loans = loans.filter(
            Q(user__username__icontains=q) | Q(user__full_name__icontains=q)
            | Q(book__title__icontains=q) | Q(book__isbn__icontains=q)
        )
    page_obj = _paginate(request, loans)
    max_renewals = services.settings.LIBRARY["MAX_RENEWALS"]
    for loan in page_obj:
        loan.can_renew = loan.status == Loan.Status.BORROWING and loan.renew_count < max_renewals
    return render(request, "portal/staff/desk.html", {
        "form": form, "page_obj": page_obj, "status": status, "q": q,
    })


@staff_required
@require_POST
def loan_return(request, pk):
    try:
        loan = services.return_book(loan_id=pk)
    except APIException as exc:
        messages.error(request, error_text(exc))
    else:
        fine = Fine.objects.filter(loan=loan).first()
        text = f"Đã ghi nhận trả “{loan.book.title}”."
        if fine:
            text += f" Quá hạn {loan.overdue_days} ngày, tiền phạt {int(fine.amount):,} đ.".replace(",", ".")
        messages.success(request, text)
    return redirect("portal:staff_desk")


@staff_required
@require_POST
def loan_renew(request, pk):
    try:
        loan = services.renew_loan(loan_id=pk)
    except APIException as exc:
        messages.error(request, error_text(exc))
    else:
        messages.success(request, f"Đã gia hạn phiếu #{loan.pk}. Hạn trả mới: {loan.due_date:%d/%m/%Y}.")
    return redirect("portal:staff_desk")


# ---------------------------------------------------------------------------
# Tiền phạt
# ---------------------------------------------------------------------------
@staff_required
def fine_list(request):
    state = request.GET.get("state", "unpaid")
    fines = Fine.objects.select_related("loan", "loan__user", "loan__book")
    if state == "unpaid":
        fines = fines.filter(is_paid=False)
    elif state == "paid":
        fines = fines.filter(is_paid=True)
    return render(request, "portal/staff/fine_list.html", {"page_obj": _paginate(request, fines), "state": state})


@staff_required
@require_POST
def fine_pay(request, pk):
    fine = get_object_or_404(Fine, pk=pk)
    if fine.is_paid:
        messages.error(request, "Tiền phạt này đã được thanh toán.")
    else:
        fine.is_paid = True
        fine.save(update_fields=["is_paid"])
        messages.success(request, f"Đã ghi nhận thu tiền phạt phiếu #{fine.loan_id}.")
    return redirect("portal:staff_fines")
