from unittest.mock import patch
from datetime import datetime
from dataclasses import replace
from django.test import TestCase

from ...packages.core.recorders import POWRecorderRedis
from ...packages.core.managers import POWManager
from ...packages.helpers.converters import bytes_to_base64url
from ...packages.helpers.structs import POWResponse
from ...packages.helpers.exceptions import BadNonce, BadOptions
from .._helpers.solve_pow import solve_pow


class TestPOWManager(TestCase):
    def setUp(self):
        self.manager = POWManager(difficulty=1, challenge_timeout=100, challenge_timein=0, recorder=POWRecorderRedis())
        self.cache_client = self.manager.recorder.cache_client
        self.responses = []

    def tearDown(self) -> None:
        self.cleanUpStorage(self.responses)

    def cleanUpStorage(self, responses: list[POWResponse]):
        for response in responses:
            cache_key = f"pow_response:{bytes_to_base64url(response.options.challenge + response.nonce)}"
            self.cache_client.delete(cache_key)

    def testVerifyResponse(self):
        """
        1. Test if it rejects an expired response (+ test expiry boundary).
        2. Test if it rejects a response with tampered options.
        3. Test if it rejects a response when tokens are exhausted (replay / overuse).
        4. Test if it rejects a response before timein.
        """
        with patch.object(self.manager.recorder, 'consume_token', return_value=0):
            # 1. Test if it rejects an expired response (+ test expiry boundary).
            signing_time = int(datetime(3000, 1, 1, 1, 0, 0, 0).timestamp())
            verifying_time_a = signing_time + 101
            verifying_time_b = signing_time + 100
            with patch('time.time', return_value=signing_time):
                options = self.manager.generate_options()
                nonce = solve_pow(challenge=options.challenge, difficulty=options.difficulty, nonce_min=options.nonceMinSize, algorithm=options.algorithm)
                response = POWResponse(options=options, nonce=nonce)

            with patch('time.time', return_value=verifying_time_a):
                with self.assertRaises(BadOptions):
                    self.manager.verify_response(response)

            with patch('time.time', return_value=verifying_time_b):
                self.manager.verify_response(response)

        # 2. Test if it rejects a response with tampered options.
        options = self.manager.generate_options()
        nonce = solve_pow(challenge=options.challenge, difficulty=options.difficulty, nonce_min=options.nonceMinSize, algorithm=options.algorithm)
        response = POWResponse(options=options, nonce=nonce)
        self.manager.verify_response(response)

        tampered_options = [
            replace(options, challenge=b"tampered"),
            replace(options, difficulty=options.difficulty + 1),
            replace(options, signingTime=options.signingTime + 1),
            replace(options, timeout=options.timeout + 1),
            replace(options, timein=options.timein + 1),
            replace(options, nonceMinSize=options.nonceMinSize + 1),
            replace(options, signature=b"tampered"),
        ]
        for opt in tampered_options:
            tampered_response = POWResponse(
                options=opt,
                nonce=nonce,
            )
            with self.assertRaises(BadOptions):
                self.manager.verify_response(tampered_response)

        # 3. Test if it rejects a response when tokens are exhausted (overuse/replay).
        # Set grant=1, cost=1 so the single response gets completely exhausted on first use.
        options = self.manager.generate_options()
        nonce = solve_pow(challenge=options.challenge, difficulty=options.difficulty, nonce_min=options.nonceMinSize, algorithm=options.algorithm)
        response = POWResponse(options=options, nonce=nonce)
        self.responses.append(response)

        # First use succeeds (consumes the 1 available token)
        self.manager.verify_response(response, token_grant=1, token_cost=1)

        # Second use fails because tokens are now insufficient (raises BadNonce via InsufficientTokens)
        with self.assertRaises(BadNonce):
            self.manager.verify_response(response, token_grant=1, token_cost=1)

        # 4. Test if it rejects a response before timein.
        self.manager.challenge_timein = 2
        with patch("time.time", return_value=1000):
            options = self.manager.generate_options()

        nonce = solve_pow(
            challenge=options.challenge,
            difficulty=options.difficulty,
            nonce_min=options.nonceMinSize,
            algorithm=options.algorithm,
        )
        response = POWResponse(options=options, nonce=nonce)

        with patch("time.time", return_value=1001):
            with self.assertRaises(BadOptions):
                self.manager.verify_response(response)

        with patch("time.time", return_value=1002):
            self.manager.verify_response(response)