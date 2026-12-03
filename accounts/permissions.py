from rest_framework.permissions import SAFE_METHODS, BasePermission


def _is_staff_role(user):
    return bool(user and user.is_authenticated and user.role in ("librarian", "admin"))


class IsLibrarianOrAdmin(BasePermission):
    """Chỉ Thủ thư hoặc Quản trị viên."""

    message = "Chỉ thủ thư hoặc quản trị viên mới có quyền thực hiện thao tác này."

    def has_permission(self, request, view):
        return _is_staff_role(request.user)


class IsAdminRole(BasePermission):
    """Chỉ Quản trị viên."""

    message = "Chỉ quản trị viên mới có quyền thực hiện thao tác này."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == "admin")


class IsLibrarianOrReadOnly(BasePermission):
    """Ai cũng được xem (GET); chỉ Thủ thư/Quản trị viên được thêm, sửa, xóa."""

    message = "Chỉ thủ thư hoặc quản trị viên mới được thêm, sửa, xóa dữ liệu."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return _is_staff_role(request.user)
