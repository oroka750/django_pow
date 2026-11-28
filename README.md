# django_pow

A Django implementation of Proof-of-Work-based rate limiting with simple decorator and middleware usage.

This library also includes a browser implementation (fetch wrapper) using WebWorkers and WebAssembly.

## Limitations & Precautions

PoW helps mitigate resource exhaustion at the application layer and downstream services (e.g. databases) by requiring clients to perform computational work before accessing protected endpoints.

However, it does not replace infrastructure-level Denial of Service (DoS) mitigation or conventional rate limiting. In particular, it does not prevent invalid requests from consuming application or cache resources.

### Browser Integration

A Single Page Application (SPA) is the recommended usage pattern, as the `Fetcher` instance can be maintained throughout the application's lifecycle.

Destroying or recreating the `Fetcher` instance while PoW computation or token rotation is in progress may interrupt those operations.

### Impact on Client Devices

Proof-of-work requires client devices to perform computational work, consuming CPU resources and potentially increasing power consumption.

Depending on the configured difficulty and device capabilities, this may result in:

- Increased CPU utilization and battery consumption.
- Additional heat generation, particularly on mobile devices.
- Increased request latency on low-performance devices.
- Reduced responsiveness of other applications or browser tabs when computational resources are limited.

A difficulty testing interface is available in the example project.


## Requirements & Dependencies
- Python 3.10+
- Django 4.2+
- Redis 4.0+

## Example Usage

### ---Django---
#### With decorator
```python
# project/app/views.py

from pow.decorators import require_pow

@require_pow(cost=3)
# Other decorators...
def my_heavy_loading_view(request):
    ...
```

#### With middleware
```python
# project/settings.py

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "pow.middlewares.PowMiddleware",
    # Other middleware...
]
```

**Note**: Decorator/Middleware ordering affects which decorator/middleware executes before PoW verification. 
To save application resources, place them as early as possible.

### ---Browser---
```typescript
import { Fetcher } from '@fetcher/src/fetcher'
import { PowMiddleware } from '@fetcher/src/integrations/pow/middlewares'
import { CsrfMiddleware } from '@fetcher/src/integrations/csrf/middlewares'

const fetcher = new Fetcher([
    new CsrfMiddleware(),
    new PowMiddleware()
])

const response = await fetcher.fetch(
    "https://my-django.com/my-app/my-heavy-loading-view",
    {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: data }),
    }
)
```

**Note**: To avoid wasting valid PoW responses, place `PowMiddleware` as late as possible in the middleware chain, contrary to the server setup.


## Quick Start

### Install
powershell (Windows)
```powershell
# cd path/to/your/frontend/project   (Where your node_modules lives in)
git clone https://github.com/oroka750/django_pow
python -m pip install ./django_pow/server[redis]
npm pack ./django_pow/browser
npm install ./fetcher-src-0.1.0.tgz
Remove-Item -Recurse -Force django_pow
Remove-Item -Recurse -Force fetcher-src-0.1.0.tgz
```

bash (mac)
```bash
# cd path/to/your/frontend/project (Where your node_modules lives in)
git clone https://github.com/oroka750/django_pow
python -m pip install './django_pow/server[redis]'
npm pack ./django_pow/browser
npm install ./fetcher-src-0.1.0.tgz
rm -rf django_pow
rm -f fetcher-src-0.1.0.tgz
```


### Setup Django

```python
# project/settings.py
import os
from pow.core.managers import PowManager
from pow.integrations.redis import PowTokenStoreRedis
from redis import Redis

INSTALLED_APPS = [
    # Other apps...
    'pow.apps.PowConfig',
]

...

POW_MANAGER = PowManager(
    key="my_super_strong_key".encode(),     # Replace with cryptographically secret one in production.
    difficulty=20,
    challenge_timeout=3600,
)

pow_cache_client = Redis(
    host="cache",
    port=6379,
    db=0,
    password="my_super_strong_password",    # Replace with cryptographically secret one in production.
)
pow_cache_client.config_set("maxmemory-policy", "noeviction")

POW_TOKEN_STORE = PowTokenStoreRedis(pow_cache_client)
```


## Try Example Project

powershell (Windows)
```powershell
# cd path/to/your/sandbox
python -m venv .venv
.\.venv\Scripts\Activate.ps1
git clone https://github.com/oroka750/django_pow
cd django_pow
python -m pip install --upgrade pip
python -m pip install "./server[redis]"
cd ./example/backend
python manage.py runserver
```

bash (mac)
```bash
# cd path/to/your/sandbox
python3 -m venv .venv
source .venv/bin/activate
git clone https://github.com/oroka750/django_pow
cd django_pow
python -m pip install --upgrade pip
python -m pip install './server[redis]'
cd example/backend
python manage.py runserver
```