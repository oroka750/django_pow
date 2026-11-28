import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.test import TestCase

from pow.core.managers import PowManager
from pow.core.stores import PowTokenStoreLocMem
from pow.helpers.exceptions import InsufficientTokens, InvalidArgument


class TestPowTokenStoreLocMem(TestCase):
    def setUp(self):
        self.manager = PowManager(
            key=b"test_secret_key_1234567890",
            difficulty=1,
            challenge_timeout=100,
            token_grant=3,
            token_cost=1
        )
        self.token_store = PowTokenStoreLocMem()
        self.manager.finalize(self.token_store)
        self.token_key = "pow_response:test_locmem_token_key"

    def testConsumeTokenInitializationAndConsumption(self):
        # First-time hit: grant=3, cost=1 -> initializes to 2, returns 2
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 2)

        # Subsequent hit: consumes 1 more -> returns 1
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 1)

    def testInsufficientTokens(self):
        # Initialize with 1 token remaining (grant=2, cost=1)
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=2,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 1)

        # Consume the last token (cost=1 -> remaining becomes 0)
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=2,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 0)

        # Exhausted
        with self.assertRaises(InsufficientTokens):
            self.token_store.consume_token(
                token_key=self.token_key,
                grant=2,
                cost=1,
                expiry=60
            )

    def testExpiry(self):
        # Initialize with 1 second expiry
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=1
        )
        self.assertEqual(remaining, 2)

        # Simulate expiration
        time.sleep(1.05)

        # After expiry, the key should be re-initialized as new
        remaining = self.token_store.consume_token(
            token_key=self.token_key,
            grant=3,
            cost=1,
            expiry=60
        )
        self.assertEqual(remaining, 2)

    def testInvalidArgument(self):
        with self.assertRaises(InvalidArgument):
            self.token_store.consume_token(12345, 3, 1, 60)

        with self.assertRaises(InvalidArgument):
            self.token_store.consume_token(self.token_key, 0, 1, 60)

        with self.assertRaises(InvalidArgument):
            self.token_store.consume_token(self.token_key, 3, -1, 60)

        with self.assertRaises(InvalidArgument):
            self.token_store.consume_token(self.token_key, 2, 3, 60)

        with self.assertRaises(InvalidArgument):
            self.token_store.consume_token(self.token_key, 3, 1, 0)

    def testRaceCondition(self):
        # Pre-initialize key with exactly 1 token remaining (grant=2, cost=1)
        self.token_store.consume_token(self.token_key, 2, 1, 60)

        def consume():
            try:
                self.token_store.consume_token(
                    token_key=self.token_key,
                    grant=2,
                    cost=1,
                    expiry=60
                )
                return True
            except InsufficientTokens:
                return False

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(consume) for _ in range(10)]
            results = [future.result() for future in as_completed(futures)]

        # Exactly 1 thread should succeed, 9 should fail
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 9)
