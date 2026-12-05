"""Cổng độc giả: trang chủ, tra cứu, chi tiết sách, đăng ký, tài khoản cá nhân."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.core.paginator import Paginator
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework.exceptions import APIException

from catalog.models import Book, Category
from circulation import services
from circulation.models import Fine, Loan

from .forms import LoginForm, ProfileForm, RegisterForm, SearchForm
from .search import search_books

PAGE_SIZE = 12
ADVANCED_FIELDS = ("adv", "title", "author", "isbn", "publisher", "category", "doc_type", "year_from", "year_to",
                   "available_only", "match")


def error_text(exc):
    """Lấy nội dung lỗi nghiệp vụ (BusinessRuleError, ConflictError, NotFound) để hiển thị cho người dùng."""
    detail = exc.detail
    if isinstance(detail, (list, tuple)):
        return " ".join(str(item) for item in detail)
    return str(detail)


# ---------------------------------------------------------------------------
# Trang chủ và tra cứu
# ---------------------------------------------------------------------------
def home(request):
    latest = Book.objects.select_related("category").prefetch_related("authors").order_by("-id")[:8]
    popular = list(services.top_books(6))
    categories = Category.objects.annotate(book_count=Count("books")).filter(book_count__gt=0)
    totals = Book.objects.aggregate(titles=Count("id"), copies=Sum("total_copies"))
    context = {
        "latest": latest,
        "popular": popular,
        "categories": categories,
        "titles": totals["titles"] or 0,
        "copies": totals["copies"] or 0,
        "search_form": SearchForm(),
    }
    return render(request, "portal/home.html", context)


def search(request):
    form = SearchForm(request.GET or None)
    page_obj = None
    count = 0
    if form.is_bound and not form.is_valid():
        results = Book.objects.none()
    else:
        cleaned = form.cleaned_data if form.is_bound else {}
        results = search_books(cleaned)
    paginator = Paginator(results, PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get("page"))
    count = paginator.count
    show_advanced = any(request.GET.get(name) for name in ADVANCED_FIELDS) or bool(form.errors)
    return render(request, "portal/search.html", {
        "form": form,
        "page_obj": page_obj,
        "count": count,
        "show_advanced": show_advanced,
        "has_query": bool(request.GET.get("q")) or show_advanced,
    })


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.select_related("category").prefetch_related("authors"), pk=pk)
    related = (
        Book.objects.filter(category=book.category).exclude(pk=book.pk).prefetch_related("authors")[:4]
        if book.category_id else []
    )
    my_loan = None
    if request.user.is_authenticated:
        my_loan = Loan.objects.filter(
            user=request.user, book=book, status__in=services.ACTIVE_STATUSES
        ).first()
    return render(request, "portal/book_detail.html", {
        "book": book,
        "borrowed": book.total_copies - book.available_copies,
        "related": related,
        "my_loan": my_loan,
    })


def about(request):
    return render(request, "portal/about.html")


# ---------------------------------------------------------------------------
# Đăng nhập, đăng ký
# ---------------------------------------------------------------------------
class PortalLoginView(LoginView):
    template_name = "portal/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        if self.request.user.is_staff_role:
            return reverse("portal:staff_dashboard")
        return reverse("portal:home")


def register(request):
    if request.user.is_authenticated:
        return redirect("portal:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Đăng ký thành công. Chào mừng bạn đến với thư viện!")
        return redirect("portal:account")
    return render(request, "portal/register.html", {"form": form})


class PortalPasswordChangeView(PasswordChangeView):
    template_name = "portal/password_change.html"
    success_url = reverse_lazy("portal:account")

    def form_valid(self, form):
        messages.success(self.request, "Đã đổi mật khẩu.")
        return super().form_valid(form)


# ---------------------------------------------------------------------------
# Tài khoản của tôi
# ---------------------------------------------------------------------------
@login_required
def account(request):
    services.refresh_overdue()
    today = timezone.localdate()
    max_renewals = services.settings.LIBRARY["MAX_RENEWALS"]

    loans = list(Loan.objects.filter(user=request.user).select_related("book", "fine"))
    active = [loan for loan in loans if loan.status in services.ACTIVE_STATUSES]
    history = [loan for loan in loans if loan.status == Loan.Status.RETURNED]
    for loan in active:
        loan.days_left = (loan.due_date - today).days
        loan.can_renew = (
            loan.status == Loan.Status.BORROWING and loan.due_date >= today and loan.renew_count < max_renewals
        )
    fines = list(Fine.objects.filter(loan__user=request.user).select_related("loan", "loan__book"))
    unpaid_total = sum((fine.amount for fine in fines if not fine.is_paid), 0)

    form = ProfileForm(request.POST or None, instance=request.user, prefix="p")
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã cập nhật thông tin cá nhân.")
        return redirect("portal:account")

    return render(request, "portal/account.html", {
        "active": active,
        "history": history,
        "fines": fines,
        "unpaid_total": unpaid_total,
        "profile_form": form,
    })


@login_required
@require_POST
def renew(request, pk):
    loan = get_object_or_404(Loan, pk=pk, user=request.user)
    try:
        updated = services.renew_loan(loan_id=loan.pk)
    except APIException as exc:
        messages.error(request, error_text(exc))
    else:
        messages.success(
            request,
            f"Đã gia hạn “{loan.book.title}”. Hạn trả mới: {updated.due_date:%d/%m/%Y}.",
        )
    return redirect("portal:account")
