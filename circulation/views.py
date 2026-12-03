from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsLibrarianOrAdmin
from config.exceptions import BusinessRuleError

from . import services
from .models import Fine, Loan
from .serializers import FineSerializer, LoanCreateSerializer, LoanSerializer, TopBookSerializer


class LoanViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """FR08-FR11 - Mượn, trả, gia hạn và xem phiếu mượn.

    - Thủ thư/quản trị viên: xem tất cả phiếu, lập phiếu mượn, ghi nhận trả.
    - Độc giả: chỉ xem phiếu của chính mình và gia hạn phiếu của mình.
    """

    serializer_class = LoanSerializer

    def get_permissions(self):
        if self.action in ("create", "return_book"):
            return [IsLibrarianOrAdmin()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "create":
            return LoanCreateSerializer
        return LoanSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # khi sinh tài liệu API
            return Loan.objects.none()
        services.refresh_overdue()
        queryset = Loan.objects.select_related("user", "book", "fine")
        user = self.request.user
        if user.role == "reader":
            queryset = queryset.filter(user=user)

        params = self.request.query_params
        status_param = params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)
        user_param = params.get("user")
        if user_param and user.role != "reader":
            queryset = queryset.filter(user_id=user_param)
        return queryset

    @extend_schema(request=LoanCreateSerializer, responses={201: LoanSerializer})
    def create(self, request):
        """Lập phiếu mượn sách cho độc giả (FR08)."""
        serializer = LoanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loan = services.borrow_book(
            reader_id=serializer.validated_data["user"],
            book_id=serializer.validated_data["book"],
        )
        loan = self.get_queryset().get(pk=loan.pk)
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=LoanSerializer)
    @action(detail=True, methods=["post"], url_path="return")
    def return_book(self, request, pk=None):
        """Ghi nhận trả sách; tự tính tiền phạt nếu quá hạn (FR09, FR12)."""
        loan = services.return_book(loan_id=pk)
        loan = self.get_queryset().get(pk=loan.pk)
        return Response(LoanSerializer(loan).data)

    @extend_schema(request=None, responses=LoanSerializer)
    @action(detail=True, methods=["post"], url_path="renew")
    def renew(self, request, pk=None):
        """Gia hạn phiếu mượn (FR11). Độc giả chỉ gia hạn được phiếu của mình."""
        loan = self.get_object()  # độc giả không phải chủ phiếu sẽ nhận 404
        services.renew_loan(loan_id=loan.pk)
        loan = self.get_queryset().get(pk=loan.pk)
        return Response(LoanSerializer(loan).data)


class FineViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """FR12 - Xem tiền phạt và ghi nhận thanh toán (thủ thư)."""

    serializer_class = FineSerializer

    def get_permissions(self):
        if self.action == "pay":
            return [IsLibrarianOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # khi sinh tài liệu API
            return Fine.objects.none()
        queryset = Fine.objects.select_related("loan", "loan__user", "loan__book")
        user = self.request.user
        if user.role == "reader":
            queryset = queryset.filter(loan__user=user)
        is_paid = self.request.query_params.get("is_paid")
        if is_paid is not None:
            queryset = queryset.filter(is_paid=is_paid.lower() in ("1", "true", "yes"))
        return queryset

    @extend_schema(request=None, responses=FineSerializer)
    @action(detail=True, methods=["post"], url_path="pay")
    def pay(self, request, pk=None):
        """Ghi nhận đã thanh toán tiền phạt."""
        fine = self.get_object()
        if fine.is_paid:
            raise BusinessRuleError("Tiền phạt này đã được thanh toán.")
        fine.is_paid = True
        fine.save(update_fields=["is_paid"])
        return Response(FineSerializer(fine).data)


class TopBooksView(APIView):
    """FR13 - Thống kê sách được mượn nhiều nhất."""

    permission_classes = [IsLibrarianOrAdmin]

    @extend_schema(
        parameters=[OpenApiParameter("limit", OpenApiTypes.INT, description="Số sách tối đa (mặc định 10)")],
        responses=TopBookSerializer(many=True),
    )
    def get(self, request):
        try:
            limit = max(1, min(int(request.query_params.get("limit", 10)), 100))
        except ValueError:
            limit = 10
        return Response(TopBookSerializer(services.top_books(limit), many=True).data)


class OverdueView(APIView):
    """FR13 - Danh sách phiếu mượn quá hạn."""

    permission_classes = [IsLibrarianOrAdmin]

    @extend_schema(responses=LoanSerializer(many=True))
    def get(self, request):
        return Response(LoanSerializer(services.overdue_loans(), many=True).data)
