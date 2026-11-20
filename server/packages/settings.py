from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.cache import caches
from django.core.cache.backends.redis import RedisCache

from .core.managers import POWManager
from .core.recorders import AbstractBasePOWRecorder
from .integrations.redis import POWRecorderRedis


DEFAULT_POW_RECORDERS = {
    RedisCache: POWRecorderRedis,
}

def get_pow_recorder_class() -> type[AbstractBasePOWRecorder]:
    cache = caches["default"]

    for backend, recorder_class in DEFAULT_POW_RECORDERS.items():
        if isinstance(cache, backend):
            return recorder_class

    raise RuntimeError(
        f"Unsupported cache backend: {type(cache).__name__}"
    )


constants = {
    'POW_MANAGER': POWManager(
        key=f"{settings.SECRET_KEY}{POWManager.__module__}.{POWManager.__name__}".encode(),
        fallback_keys=[f"{key}{POWManager.__module__}.{POWManager.__name__}".encode() for key in settings.SECRET_KEY_FALLBACKS]
    ),
    'POW_RECORDER': get_pow_recorder_class(),

    # HTTP HEADER
    'POW_HTTP_HEADER_POW_REQUEST': 'X-POWRequest',
    'POW_HTTP_HEADER_POW_RESPONSE': 'X-POWResponse',
    'POW_HTTP_HEADER_POW_RESPONSE_RESULT': 'X-POWResponse-Result'
}


def _validate(constant):
    if constant not in constants:
        raise ImproperlyConfigured('Invalid settings constant.')
    
    value = getattr(settings, constant, constants[constant])

    match constant:
        case 'POW_MANAGER':
            if not isinstance(value, POWManager):
                raise ImproperlyConfigured('POW_MANAGER must be POWManager instance.')

        case 'POW_RECORDER':
            if (
                not isinstance(value, type)
                or not issubclass(value, AbstractBasePOWRecorder)
                or value is AbstractBasePOWRecorder
            ):
                raise ImproperlyConfigured('POW_RECORDER must be a concrete subclass of AbstractBasePOWRecorder')

        case (
            'POW_HTTP_HEADER_POW_REQUEST'
            | 'POW_HTTP_HEADER_POW_RESPONSE'
            | 'POW_HTTP_HEADER_POW_RESPONSE_RESULT'
        ):
            if not isinstance(value, str):
                raise ImproperlyConfigured(f'{constant} must be str.')

    return value


def __getattr__(constant):
    return _validate(constant)