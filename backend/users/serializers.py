from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Profile

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(
        choices=Profile.Role.choices, default=Profile.Role.PARTICIPANT
    )
    phone = serializers.CharField(required=False, allow_blank=True)
    preferred_language = serializers.ChoiceField(
        choices=Profile.Language.choices, default=Profile.Language.ENGLISH
    )

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "password", "first_name", "last_name",
            "role", "phone", "preferred_language",
        ]

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        role = validated_data.pop("role")
        phone = validated_data.pop("phone", "")
        language = validated_data.pop("preferred_language")

        user = User.objects.create_user(**validated_data)

        # The signal already created the profile, we just fill it in.
        profile = user.profile
        profile.role = role
        profile.phone = phone
        profile.preferred_language = language
        profile.save()
        return user

    def to_representation(self, instance):
        return UserSerializer(instance).data


class UserSerializer(serializers.ModelSerializer):
    """Used by /api/auth/me/. Profile fields are flattened for simplicity."""

    role = serializers.CharField(source="profile.role", read_only=True)
    phone = serializers.CharField(
        source="profile.phone", required=False, allow_blank=True
    )
    preferred_language = serializers.ChoiceField(
        source="profile.preferred_language",
        choices=Profile.Language.choices,
        required=False,
    )

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name",
            "role", "phone", "preferred_language",
        ]
        read_only_fields = ["id", "username", "role"]

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", {})

        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()

        for field, value in profile_data.items():
            setattr(instance.profile, field, value)
        instance.profile.save()
        return instance
