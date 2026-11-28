SECRET_KEY = "test-secret-key"
SECRET_KEY_FALLBACKS = []

INSTALLED_APPS = [
    "pow.apps.PowConfig",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    },
}

ROOT_URLCONF = "tests.settings"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
