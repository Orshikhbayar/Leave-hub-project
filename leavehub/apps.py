"""LeaveHub app-ын Django бүртгэлийн тохиргоо."""

from django.apps import AppConfig


class LeaveHubConfig(AppConfig):
    """LeaveHub app-ын үндсэн тохиргоо."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'leavehub'
    verbose_name = 'LeaveHub'
