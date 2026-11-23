import os
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import path
from unittest.mock import patch

from ..pow import settings
from ..pow.core.managers import POWManager
from ..pow.core.recorders import POWRecorderLocMem
from ..pow.helpers import structs
from ..pow.helpers.exceptions import BadNonce
from ..pow.middlewares import POWMiddleware


def sample_view(request):
    return HttpResponse("Success", content_type="text/plain")


urlpatterns = [
    path("test-view/", sample_view),
]

test_manager = POWManager(
    key=b"test_secret_key_1234567890",
    difficulty=1,
    token_grant=6,
    token_cost=3
)
test_recorder = POWRecorderLocMem()
test_manager.finalize(test_recorder)


@override_settings(
    POW_MANAGER=test_manager,
    POW_RECORDER=test_recorder,
    POW_HTTP_HEADER_POW_RESPONSE='X-POWResponse',
    POW_HTTP_HEADER_POW_REQUEST='X-POWRequest',
    MIDDLEWARE=[
        'django.contrib.sessions.middleware.SessionMiddleware',
        'django.middleware.common.CommonMiddleware',
        'pow.middlewares.POWMiddleware'
    ],
    ROOT_URLCONF=__name__
)
class TestPOWMiddleware(TestCase):
    def setUp(self):
        self.manager = settings.POW_MANAGER
        self.client = Client()
        self.header_request = settings.POW_HTTP_HEADER_POW_REQUEST
        self.header_response = settings.POW_HTTP_HEADER_POW_RESPONSE

    def test_middleware_no_pow_response_header(self):
        """
        Test that a request without a PoW response header is rejected with 403
        and includes an X-POWRequest header with status 'REQUIRED'.
        """
        response = self.client.get("/test-view/")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"error": "pow required"})
        self.assertIn(self.header_request, response.headers)

        # Verify the attached request header indicates REQUIRED
        pow_req = structs.POWRequest.from_json(response.headers[self.header_request])
        self.assertEqual(pow_req.status, structs.POWRequestStatusCode.REQUIRED)

    def test_middleware_valid_pow_response(self):
        """
        Test that a valid PoW response successfully passes verification,
        executes the view, and returns 200.
        """
        options = self.manager.generate_options()
        pow_response = structs.POWResponse(options=options, nonce=b'\x01')

        # Mock verify_response to succeed and return remaining tokens (e.g., 3)
        with patch.object(POWManager, 'verify_response', return_value=3):
            response = self.client.get(
                "/test-view/",
                **{f"HTTP_{self.header_response.upper().replace('-', '_')}": pow_response.to_json()}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode(), "Success")
        # Remaining tokens = 3. Since (3 * 3 = 9 >= grant of 6), no request header is attached.
        self.assertIsNone(response.headers.get(self.header_request, None))

    def test_middleware_low_tokens_suggested_header(self):
        """
        Test that when remaining tokens are low (below 1/3 of grant),
        an X-POWRequest header with status 'SUGGESTED' is attached to a 200 response.
        """
        options = self.manager.generate_options()
        pow_response = structs.POWResponse(options=options, nonce=b'\x02')

        # Mock verify_response to return remaining tokens = 1 (1 * 3 = 3 < grant of 6)
        with patch.object(POWManager, 'verify_response', return_value=1):
            response = self.client.get(
                "/test-view/",
                **{f"HTTP_{self.header_response.upper().replace('-', '_')}": pow_response.to_json()}
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.header_request, response.headers)

        pow_req = structs.POWRequest.from_json(response.headers[self.header_request])
        self.assertEqual(pow_req.status, structs.POWRequestStatusCode.SUGGESTED)

    def test_middleware_invalid_pow_response(self):
        """
        Test that an invalid or tampered PoW response raises an exception during verification,
        results in a 403 response, and attaches an X-POWRequest header with status 'REQUIRED'.
        """
        with patch.object(POWManager, 'verify_response', side_effect=BadNonce("Invalid")):
            response = self.client.get(
                "/test-view/",
                **{f"HTTP_{self.header_response.upper().replace('-', '_')}": "malformed_or_invalid_json"}
            )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"error": "pow required"})
        self.assertIn(self.header_request, response.headers)

        pow_req = structs.POWRequest.from_json(response.headers[self.header_request])
        self.assertEqual(pow_req.status, structs.POWRequestStatusCode.REQUIRED)
