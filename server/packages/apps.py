from django.apps import AppConfig

class POWConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'backend.pow'
    label = 'pow'

    def ready(self):
        from . import settings

        if not settings.POW_MANAGER._finalized:
            settings.POW_MANAGER.finalize(settings.POW_RECORDER())