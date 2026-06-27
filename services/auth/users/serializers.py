"""Serializers for registration, profile, and JWT issuance."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Profile

User = get_user_model()


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ["full_name", "phone", "shipping_address", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "is_active", "date_joined", "profile"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    # write_only so the password never appears in a response; validate_password
    # runs Django's configured password validators (length, common, numeric...).
    password = serializers.CharField(
        write_only=True, validators=[validate_password], style={"input_type": "password"}
    )
    full_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["id", "email", "password", "full_name"]

    def create(self, validated_data):
        full_name = validated_data.pop("full_name", "")
        user = User.objects.create_user(**validated_data)
        # Profile is auto-created by the post_save signal; fill in the name.
        if full_name:
            user.profile.full_name = full_name
            user.profile.save(update_fields=["full_name"])
        return user


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    SimpleJWT already authenticates with USERNAME_FIELD (our email). We override
    only get_token to embed a couple of identity claims in the JWT, so the
    gateway can forward them downstream without an extra round-trip to auth.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["is_staff"] = user.is_staff
        return token
