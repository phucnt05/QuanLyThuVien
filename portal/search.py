"""Tìm kiếm sách: cơ bản (một ô từ khóa) và nâng cao (nhiều điều kiện, VÀ/HOẶC)."""
from django.db.models import Q

from catalog.models import Book

SORTS = {
    "title": ("title",),
    "newest": ("-id",),
    "year_desc": ("-publish_year", "title"),
    "year_asc": ("publish_year", "title"),
}


def _keyword_q(text):
    """Từ khóa chung: mọi từ đều phải xuất hiện ở nhan đề, ISBN, nhà xuất bản hoặc tên tác giả."""
    combined = Q()
    for term in text.split():
        combined &= (
            Q(title__icontains=term)
            | Q(isbn__icontains=term)
            | Q(publisher__icontains=term)
            | Q(authors__full_name__icontains=term)
        )
    return combined


def search_books(cleaned):
    """Nhận dữ liệu đã kiểm tra của SearchForm, trả về QuerySet sách."""
    text_conditions = []

    if cleaned.get("q"):
        text_conditions.append(_keyword_q(cleaned["q"]))
    if cleaned.get("title"):
        text_conditions.append(Q(title__icontains=cleaned["title"]))
    if cleaned.get("author"):
        text_conditions.append(Q(authors__full_name__icontains=cleaned["author"]))
    if cleaned.get("isbn"):
        text_conditions.append(Q(isbn__icontains=cleaned["isbn"]))
    if cleaned.get("publisher"):
        text_conditions.append(Q(publisher__icontains=cleaned["publisher"]))

    queryset = Book.objects.select_related("category").prefetch_related("authors")

    if text_conditions:
        combined = text_conditions[0]
        for condition in text_conditions[1:]:
            combined = combined | condition if cleaned.get("match") == "any" else combined & condition
        queryset = queryset.filter(combined)

    # Các bộ lọc giới hạn luôn kết hợp bằng VÀ.
    if cleaned.get("category"):
        queryset = queryset.filter(category=cleaned["category"])
    if cleaned.get("doc_type"):
        queryset = queryset.filter(doc_type=cleaned["doc_type"])
    if cleaned.get("year_from"):
        queryset = queryset.filter(publish_year__gte=cleaned["year_from"])
    if cleaned.get("year_to"):
        queryset = queryset.filter(publish_year__lte=cleaned["year_to"])
    if cleaned.get("available_only"):
        queryset = queryset.filter(available_copies__gt=0)

    return queryset.order_by(*SORTS.get(cleaned.get("sort") or "title", SORTS["title"])).distinct()
