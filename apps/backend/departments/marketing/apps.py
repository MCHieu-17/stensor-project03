from django.apps import AppConfig


class MarketingConfig(AppConfig):
    name = "departments.marketing"
    label = "marketing"

    def ready(self) -> None:
        from . import handlers  # noqa: F401  (registers task handlers)
