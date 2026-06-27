from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "users"

    def ready(self):
        # Register signal handlers (auto-create a Profile per User).
        from . import signals  # noqa: F401
