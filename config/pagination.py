from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Phân trang mặc định: 10 mục/trang, có thể đổi bằng ?page_size= (tối đa 100)."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100
