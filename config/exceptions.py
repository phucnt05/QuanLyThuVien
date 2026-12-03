from rest_framework import status
from rest_framework.exceptions import APIException


class BusinessRuleError(APIException):
    """Vi phạm quy tắc nghiệp vụ (trả về HTTP 400)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Vi phạm quy tắc nghiệp vụ."
    default_code = "business_rule"


class ConflictError(APIException):
    """Xung đột trạng thái dữ liệu, ví dụ sách đã hết (trả về HTTP 409)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Xung đột dữ liệu."
    default_code = "conflict"
