"""Minimal admin so the custom user model is browsable in Django admin."""
from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Profile

User = get_user_model()


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "is_active", "is_staff", "date_joined")
    search_fields = ("email",)
    ordering = ("-date_joined",)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "full_name", "phone")
    search_fields = ("user__email", "full_name")
