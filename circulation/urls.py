from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("loans", views.LoanViewSet, basename="loan")
router.register("fines", views.FineViewSet, basename="fine")

urlpatterns = [
    path("stats/top-books/", views.TopBooksView.as_view(), name="stats-top-books"),
    path("stats/overdue/", views.OverdueView.as_view(), name="stats-overdue"),
    path("", include(router.urls)),
]
