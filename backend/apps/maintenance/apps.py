from django.apps import AppConfig

class MaintenanceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.maintenance'
    verbose_name = 'إدارة الصيانة'

    def ready(self):
        from . import signals  # noqa: F401
