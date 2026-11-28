from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .core.managers import PowManager
from .core.stores import AbstractBasePowTokenStore, PowTokenStoreLocMem


constants = {
    'POW_MANAGER': PowManager(
        key=f"{settings.SECRET_KEY}{PowManager.__module__}.{PowManager.__name__}".encode(),
        fallback_keys=[f"{key}{PowManager.__module__}.{PowManager.__name__}".encode() for key in settings.SECRET_KEY_FALLBACKS]
    ),
    'POW_TOKEN_STORE': PowTokenStoreLocMem(),

    # HTTP HEADER
    'POW_HTTP_HEADER_POW_REQUEST': 'X-Pow-Request',
    'POW_HTTP_HEADER_POW_RESPONSE': 'X-Pow-Response',
}


def _validate(constant):
    if constant not in constants:
        raise ImproperlyConfigured('Invalid settings constant.')
    
    value = getattr(settings, constant, constants[constant])

    match constant:
        case 'POW_MANAGER':
            if not isinstance(value, PowManager):
                raise ImproperlyConfigured('POW_MANAGER must be PowManager instance.')

        case 'POW_TOKEN_STORE':
            if not isinstance(value, AbstractBasePowTokenStore):
                raise ImproperlyConfigured('POW_TOKEN_STORE must be a concrete subclass of AbstractBasePowTokenStore')

        case (
            'POW_HTTP_HEADER_POW_REQUEST'
            | 'POW_HTTP_HEADER_POW_RESPONSE'
        ):
            if not isinstance(value, str):
                raise ImproperlyConfigured(f'{constant} must be str.')

    return value


def __getattr__(constant):
    return _validate(constant)