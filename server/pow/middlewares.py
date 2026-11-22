from django.http import HttpRequest, HttpResponse, JsonResponse

from . import settings
from .core.managers import POWManager
from .helpers.exceptions import BadOptions, BadNonce, Malformed
from .helpers.structs import POWResponse, POWRequest, POWRequestStatusCode


class POWMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response


    def __call__(self, request: HttpRequest) -> HttpResponse:
        manager: POWManager = settings.POW_MANAGER

        http_header_pow_request = settings.POW_HTTP_HEADER_POW_REQUEST
        http_header_pow_response = settings.POW_HTTP_HEADER_POW_RESPONSE
        
        response = JsonResponse({"error": "pow required"}, status=403)
        remaining_tokens = 0

        # Handle pow response
        pow_response_json = request.headers.get(http_header_pow_response)
        if pow_response_json is not None:
            try:
                pow_response = POWResponse.from_json(pow_response_json)
                remaining_tokens = manager.verify_response(pow_response)
            except (BadOptions, BadNonce, Malformed):
                pass
            else:
                response = self.get_response(request)

        # Handle pow request
        if (remaining_tokens * 3) < manager.token_grant:
            pow_request = POWRequest(
                manager.generate_options(),
                status=POWRequestStatusCode.REQUIRED if remaining_tokens == 0 else POWRequestStatusCode.SUGGESTED
            )
            response.headers[http_header_pow_request] = pow_request.to_json()

        return response