from django.db.models import ProtectedError
from rest_framework import filters, viewsets

from accounts.permissions import IsLibrarianOrReadOnly
from config.exceptions import ConflictError

from .models import Author, Book, Category
from .serializers import AuthorSerializer, BookSerializer, CategorySerializer


class ProtectedDeleteMixin:
    """Trả về HTTP 409 (thay vì lỗi 500) khi xóa bản ghi đang được tham chiếu."""

    protected_message = "Không thể xóa vì dữ liệu này đang được sử dụng."

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise ConflictError(self.protected_message)


class CategoryViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """FR04 - Quản lý thể loại. Ai cũng xem được; chỉ thủ thư/quản trị viên được ghi."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsLibrarianOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class AuthorViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """FR04 - Quản lý tác giả. Ai cũng xem được; chỉ thủ thư/quản trị viên được ghi."""

    queryset = Author.objects.all()
    serializer_class = AuthorSerializer
    permission_classes = [IsLibrarianOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["full_name"]


class BookViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """FR05, FR06 - Quản lý sách; tìm kiếm, lọc, sắp xếp, phân trang.

    Tham số truy vấn cho danh sách:
    - search: tìm theo tiêu đề, ISBN, tên tác giả
    - category: lọc theo id thể loại
    - available=true: chỉ lấy sách còn
    - ordering: title, publish_year, id (thêm dấu - để sắp xếp giảm dần)
    - page, page_size: phân trang
    """

    serializer_class = BookSerializer
    permission_classes = [IsLibrarianOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "isbn", "authors__full_name"]
    ordering_fields = ["title", "publish_year", "id"]
    protected_message = "Không thể xóa sách vì đã có phiếu mượn liên quan."

    def get_queryset(self):
        queryset = Book.objects.select_related("category").prefetch_related("authors")
        params = self.request.query_params

        category = params.get("category")
        if category:
            queryset = queryset.filter(category_id=category)

        if params.get("available", "").lower() in ("1", "true", "yes"):
            queryset = queryset.filter(available_copies__gt=0)

        return queryset
