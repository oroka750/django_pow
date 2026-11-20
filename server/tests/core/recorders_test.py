from concurrent.futures import ThreadPoolExecutor, as_completed
from django.test import TestCase

from ...packages.core.managers import POWManager
from ...packages.helpers.exceptions import InsufficientTokens, InvalidArgument


class TestPOWRecorderRedis(TestCase):
    def setUp(self):
        self.manager = POWManager(difficulty=1, challenge_timeout=100, token_grant=3, token_cost=1)
        self.cache_client = self.manager.recorder.cache_client
        self.token_key = "pow_response:test_token_key"

    def tearDown(self) -> None:
        self.cache_client.delete(self.token_key)

    def testConsumeTokenInitializationAndConsumption(self):
        """
        1. Test first-time consumption (initializes grant - cost with TTL).
        2. Test subsequent consumption (decrements by cost).
        """
        # 1. First-time hit: grant=3, cost=1 -> initializes to 2, returns 2
        remaining = self.manager.recorder.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 2)

        # Verify TTL was set correctly
        ttl = self.cache_client.ttl(self.token_key)
        self.assertTrue(0 < ttl <= 60)

        # 2. Subsequent hit: consumes 1 more -> returns 1
        remaining = self.manager.recorder.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 1)

    def testInsufficientTokens(self):
        """
        Test if it raises InsufficientTokens when remaining tokens are less than cost.
        """
        # Initialize with 1 token remaining (grant=2, cost=1)
        remaining = self.manager.recorder.consume_token(
            token_key=self.token_key,
            grant=2,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 1)

        # Consume the last token (cost=1 -> remaining becomes 0, succeeds)
        remaining = self.manager.recorder.consume_token(
            token_key=self.token_key,
            grant=2,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 0)

        # Try consuming again when tokens are exhausted (should raise InsufficientTokens)
        with self.assertRaises(InsufficientTokens):
            self.manager.recorder.consume_token(
                token_key=self.token_key,
                grant=2,
                cost=1,
                expiry=60
            )

    def testInitialCostExceedsGrant(self):
        """
        Test if first-time consumption fails if cost is greater than or equal to grant,
        or if initial calculation results in negative tokens.
        """
        with self.assertRaises(InvalidArgument):
            # grant=1, cost=3 -> initial_tokens = -2 (< 0)
            self.manager.recorder.consume_token(
                token_key=self.token_key,
                grant=1,
                cost=3,
                expiry=60
            )

    def testInvalidArgument(self):
        """
        Test if consume_token rejects invalid arguments.
        """
        # Invalid token_key type
        with self.assertRaises(InvalidArgument):
            self.manager.recorder.consume_token(12345, 3, 1, 60)

        # Invalid grant (non-positive)
        with self.assertRaises(InvalidArgument):
            self.manager.recorder.consume_token(self.token_key, 0, 1, 60)

        # Invalid cost (non-positive)
        with self.assertRaises(InvalidArgument):
            self.manager.recorder.consume_token(self.token_key, 3, 0, 60)

        # Grant less than cost
        with self.assertRaises(InvalidArgument):
            self.manager.recorder.consume_token(self.token_key, 2, 3, 60)

        # Invalid expiry (non-positive)
        with self.assertRaises(InvalidArgument):
            self.manager.recorder.consume_token(self.token_key, 3, 1, 0)

    def testRaceCondition(self):
        """
        Test atomicity of the Redis Lua script under concurrent requests.
        """
        # Pre-initialize key with exactly 1 token remaining
        self.cache_client.set(self.token_key, 1, 60)

        def consume():
            try:
                self.manager.recorder.consume_token(
                    token_key=self.token_key,
                    grant=3,
                    cost=1,
                    expiry=60
                )
                return True
            except InsufficientTokens:
                return False

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                executor.submit(consume)
                for _ in range(10)
            ]
            results = [
                future.result()
                for future in as_completed(futures)
            ]

        # Exactly 1 thread should succeed, 9 should fail due to insufficient tokens
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 9)
        self.assertEqual(int(self.cache_client.get(self.token_key)), 0)