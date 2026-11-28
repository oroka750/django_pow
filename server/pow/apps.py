from django.apps import AppConfig

class PowConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'pow'
    label = 'pow'

    def ready(self):
        from . import settings

        if not settings.POW_MANAGER._finalized:
            settings.POW_MANAGER.finalize(settings.POW_TOKEN_STORE)