# django_pow

A Django implementation of Proof-of-work-based ratelimiting with simple decorator and middleware usage.

This library also includes a browser implementation (fetch wrapper) using WebWorkers + WebAssembly.


## Limits & Precaution
PoW helps mitigate application and its backward (i.e. database) layer resource exhaustion by requiring clients to perform computational work before accessing protected endpoints. 

But it does not replace infrastructure-level DDoS mitigation or request rate limiting: It does not prevent DDoS of invalid request from exhausting application either cache layer resource practically.


## Requirements
- Python 3.13+
- Django 6.0+ (also compatible with Django 4.2+ / 5.0+)
- Redis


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
    "pow.middlewares.POWMiddleware",
    # Other middleware...
]
```

**Note**: Decorator/Middleware ordering affects which decorator/middleware executes before PoW verification. 
To save application resources, place them as early as possible.

### ---Browser---
```typescript
import { Fetcher } from '@fetcher/core/fetcher'
import { PowMiddleware } from '@fetcher/integrations/pow/middlewares'
import { CsrfMiddleware } from '@fetcher/integrations/csrf/middlewares'

const fetcher = new Fetcher([
    new CsrfMiddleware(),
    new PowMiddleware()
])

const response = await fetcher.fetch(
    new Request(
        "https://my-django.com/my-app/my-heavy-loading-view",
        {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ data: data }),
        }
    )
)
```

**Note**: To avoid wasting valid PoW responses, place `PowMiddleware` as late as possible in the middleware chain, contrary to the server setup.


## Quick Start

### Install
```bash
git clone https://github.com/oroka750/django_pow
cd django_pow
python -m pip install ./server
npm install ./browser
```

**Note**: This does not automatically install dependencies such as Django, Redis, etc. Install them separately by following the official documentation.

### Setup Django

```python
# project/settings.py
import os
from pow.core.managers import POWManager
from pow.integrations.redis import POWRecorderRedis
from redis import Redis

INSTALLED_APPS = [
    # Other apps...
    'pow.apps.POWConfig',
]

POW_MANAGER = POWManager(
    key=os.environ["POW_KEY"].encode(),
    difficulty=20,
    challenge_timeout=3600,
)

pow_cache_client = Redis(
    host="cache",
    port=6379,
    db=0,
    password=os.environ["REDIS_PASSWORD"],
)
pow_cache_client.config_set("maxmemory-policy", "noeviction")

POW_RECORDER = POWRecorderRedis(pow_cache_client)
```
