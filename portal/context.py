from django.conf import settings


def library_info(request):
    """Đưa thông tin thư viện và quy tắc mượn trả vào mọi template."""
    return {"LIBRARY_INFO": settings.LIBRARY_INFO, "LIBRARY_RULES": settings.LIBRARY}
