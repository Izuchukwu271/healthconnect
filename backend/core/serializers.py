from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import serializers

from .models import AuditLog, Facility, SecurityEvent, User


def check_password(attrs):
    candidate = User(username=attrs["username"])
    try:
        validate_password(attrs["password"], candidate)
    except ValidationError as error:
        raise serializers.ValidationError({"password": error.messages})
    return attrs


class RegisterFacilitySerializer(serializers.Serializer):
    facility_name = serializers.CharField(max_length=150)
    kind = serializers.ChoiceField(
        choices=[c for c in Facility.Kind.choices if c[0] != Facility.Kind.REGULATOR])
    area = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True)

    def validate_facility_name(self, value):
        if Facility.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError("This facility is already registered.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def validate(self, attrs):
        return check_password(attrs)

    @transaction.atomic
    def create(self, data):
        facility = Facility.objects.create(
            name=data["facility_name"], kind=data["kind"], area=data["area"])
        user = User.objects.create_user(
            username=data["username"], password=data["password"], email=data["email"],
            facility=facility, role=User.Role.ADMIN)
        AuditLog.objects.create(facility=facility, actor=user,
                                action="facility.registered", target=facility.name)
        return user


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=User.Role.choices)
    email = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "role"]

    def validate(self, attrs):
        return check_password(attrs)

    def create(self, data):
        return User.objects.create_user(**data)


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username")

    class Meta:
        model = AuditLog
        fields = ["id", "actor", "action", "target", "created_at"]


class MeSerializer(serializers.ModelSerializer):
    facility = serializers.CharField(source="facility.name")
    facility_kind = serializers.CharField(source="facility.kind")

    class Meta:
        model = User
        fields = ["username", "role", "facility", "facility_kind"]


class FacilityProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = ["name", "kind", "area"]
        read_only_fields = ["name", "kind"]


class SecurityEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityEvent
        fields = ["id", "event", "username", "ip_address", "created_at"]
