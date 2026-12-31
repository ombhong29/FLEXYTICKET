from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'  # auto-numbered IDs
    name = 'apps.accounts'   # was 'accounts'