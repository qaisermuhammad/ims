from django.apps import AppConfig


class ContractsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.contracts"

    def ready(self) -> None:
        from django.conf import settings

        if not settings.TESTING:
            from apps.contracts.registry import initialize_services

            initialize_services()
