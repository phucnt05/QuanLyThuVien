from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Thông tin người dùng (xem và cập nhật bởi thủ thư/quản trị viên)."""

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "email", "role", "is_active", "date_joined"]
        read_only_fields = ["id", "username", "date_joined"]

    def validate_role(self, value):
        request = self.context.get("request")
        if (
            self.instance is not None
            and request is not None
            and request.user.role != User.Role.ADMIN
            and value != self.instance.role
        ):
            raise serializers.ValidationError("Chỉ quản trị viên mới được đổi vai trò.")
        return value


class RegisterSerializer(serializers.ModelSerializer):
    """Độc giả tự đăng ký tài khoản."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["id", "username", "password", "full_name", "email"]
        read_only_fields = ["id"]

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data.get("full_name", ""),
            role=User.Role.READER,
        )


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(style={"input_type": "password"}, trim_whitespace=False)


class LoginResponseSerializer(serializers.Serializer):
    token = serializers.CharField()
    user = UserSerializer()
