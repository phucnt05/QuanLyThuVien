from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """Giữ nguyên các tham số tìm kiếm hiện tại, chỉ thay đổi tham số được chỉ định (dùng cho phân trang)."""
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()


@register.filter
def vnd(value):
    """Định dạng số tiền: 12000 -> 12.000 đ."""
    try:
        number = int(Decimal(value))
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f"{number:,}".replace(",", ".") + " đ"


@register.filter
def hue(value):
    """Màu nền (0-359) cố định theo mã sách, dùng cho ảnh bìa mặc định."""
    try:
        return (int(value) * 47) % 360
    except (TypeError, ValueError):
        return 200
