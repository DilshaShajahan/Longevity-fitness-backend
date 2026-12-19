from datetime import date

from django.core.validators import RegexValidator
from rest_framework import serializers

from .models import Client

PHONE_VALIDATOR = RegexValidator(r"^\+?[0-9][0-9\- ]{6,18}$", "Enter a valid phone number (7-20 digits, optional +).")


class ClientSerializer(serializers.ModelSerializer):
    # Declared explicitly so uniqueness is checked case-insensitively below.
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, validators=[PHONE_VALIDATOR])

    class Meta:
        model = Client
        fields = [
            "id", "first_name", "last_name", "email", "phone", "date_of_birth",
            "gender", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_email(self, value):
        value = value.strip().lower()
        qs = Client.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A client with this email already exists.")
        return value

    def validate_date_of_birth(self, value):
        today = date.today()
        if value >= today:
            raise serializers.ValidationError("Date of birth must be in the past.")
        if today.year - value.year > 120:
            raise serializers.ValidationError("Date of birth is implausible.")
        return value
