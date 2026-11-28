import hashlib, hmac, json, secrets, struct, time

from django.http import JsonResponse, HttpRequest
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from pow.decorators import require_pow
from pow.core.managers import PowManager
from pow import settings
from pow.helpers.structs import (
    PowOptions,
    PowRequest,
    PowRequestStatusCode
)

@require_pow(0)
def init_pow(request):
    return JsonResponse({}, status=200)

def generate_custom_difficulty_challenge(request: HttpRequest):
    data: dict = json.loads(request.body)
    if not isinstance(data, dict):
        return JsonResponse({"error": "malformed request body"}, status=400)
    
    difficulty_raw = data.get("difficulty")
    if difficulty_raw is None:
        return JsonResponse({"error": "difficulty is required"}, status=400)
    try:
        difficulty = int(difficulty_raw)
        if type(difficulty) is not int or not (1 <= difficulty <= 32):
            raise ValueError()

    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid difficulty value"}, status=400)

    # Manually generate a pow request with desired difficulty
    manager: PowManager = settings.POW_MANAGER
    challenge = secrets.token_bytes(manager.challenge_len)

    signing_time = int(time.time())
    
    message = (
        challenge
        + struct.pack(">B", manager.nonce_min_len)
        + struct.pack(">B", manager.nonce_max_len)
        + struct.pack(">H", difficulty)
        + struct.pack(">Q", manager.challenge_timein)
        + struct.pack(">Q", manager.challenge_timeout)
        + struct.pack(">Q", signing_time)
        + struct.pack(">B", manager.algorithm.value)
    )

    options = PowOptions(
        challenge=challenge,
        nonceMinSize=manager.nonce_min_len,
        nonceMaxSize=manager.nonce_max_len,
        difficulty=difficulty,
        timein=manager.challenge_timein,
        timeout=manager.challenge_timeout,
        signingTime=signing_time,
        algorithm=manager.algorithm,
        signature=hmac.new(manager.key, message, hashlib.sha256).digest(),
    )

    pow_request = PowRequest(options, status=PowRequestStatusCode.REQUIRED)
    response = JsonResponse({}, status=200)
    response.headers[settings.POW_HTTP_HEADER_POW_REQUEST] = pow_request.to_json()
    return response


@require_pow(1)
@ensure_csrf_cookie
@csrf_protect
def protected_endpoint(request):
    return JsonResponse({}, status=200)