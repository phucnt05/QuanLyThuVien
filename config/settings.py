"""Cấu hình dự án Hệ thống quản lý thư viện (Django + DRF + MySQL)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Đọc cấu hình từ tệp .env (nếu có). Biến môi trường thật luôn được ưu tiên.
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Thư viện bên thứ ba
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    # Ứng dụng của dự án
    "accounts",
    "catalog",
    "circulation",
    "portal",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portal.context.library_info",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Cơ sở dữ liệu: mặc định là MySQL. Đặt DB_ENGINE=sqlite để chạy nhanh/kiểm thử
# khi chưa có MySQL.
# ---------------------------------------------------------------------------
DB_ENGINE = os.environ.get("DB_ENGINE", "mysql").strip().lower()

if DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("DB_NAME", "library_db"),
            "USER": os.environ.get("DB_USER", "library_user"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
            },
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Django REST framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API Hệ thống quản lý thư viện",
    "DESCRIPTION": (
        "Backend API quản lý thư viện (Django + Django REST framework + MySQL). "
        "Đăng nhập tại POST /api/auth/login/ để lấy token, sau đó bấm Authorize "
        "và nhập: Token <mã token>."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---------------------------------------------------------------------------
# Quy tắc nghiệp vụ của thư viện (có thể điều chỉnh tại đây)
# ---------------------------------------------------------------------------
LIBRARY = {
    "MAX_ACTIVE_LOANS": 5,   # số sách được mượn đồng thời tối đa / độc giả
    "LOAN_DAYS": 14,         # thời hạn mượn (ngày)
    "RENEW_DAYS": 7,         # số ngày được cộng thêm mỗi lần gia hạn
    "MAX_RENEWALS": 1,       # số lần gia hạn tối đa / phiếu mượn
    "FINE_PER_DAY": 2000,    # tiền phạt (đồng) / cuốn / ngày quá hạn
}

# ---------------------------------------------------------------------------
# Giao diện web (ứng dụng portal)
# ---------------------------------------------------------------------------
LOGIN_URL = "portal:login"
LOGIN_REDIRECT_URL = "portal:home"
LOGOUT_REDIRECT_URL = "portal:home"

# Thông tin hiển thị trên website. Đây là giá trị MẪU: hãy sửa cho đúng với thư viện của bạn.
LIBRARY_INFO = {
    "name": "Thư viện",
    "tagline": "Tra cứu tài liệu, theo dõi sách đang mượn và gia hạn trực tuyến",
    "address": "[Địa chỉ thư viện]",
    "email": "[email liên hệ]",
    "phone": "[số điện thoại]",
    "opening_hours": [
        "Thứ Hai – Thứ Sáu: 08:00 – 17:00",
        "Thứ Bảy: 08:00 – 11:30",
        "Chủ nhật và ngày lễ: đóng cửa",
    ],
}
