import threading, time

from abc import ABC, abstractmethod
from typing import Any

from ..helpers.exceptions import InvalidArgument, InsufficientTokens

class AbstractBasePOWRecorder(ABC):
    def __init__(self, cache_client: Any | None = None) -> None:
        raise NotImplementedError()

    @abstractmethod
    def consume_token(
        self, 
        token_key: str,
        grant: int,
        cost: int,
        expiry: int
    ) -> int:
        """
        Consumes pow token from cache storage.
        If token_key is not found, it records the token with default values.

        Arguments:
            token_key: cache key to query cache storage with.
            grant: number to be set as default when the token_key is not found.
            cost: number to subtract from token value.
            expiry: ttl to be set when the token_key is not found.

        Returns:
            an integer representing remainig tokens.
        """
        pass


class POWRecorderLocMem(AbstractBasePOWRecorder):
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._storage: dict[str, tuple[int, float]] = {}  # key -> (tokens, expire_at)

    def consume_token(
        self, 
        token_key: str,
        grant: int,
        cost: int,
        expiry: int
    ) -> int:
        if not isinstance(token_key, str):
            raise InvalidArgument("token_key must be a str..")

        if type(grant) is not int or grant <= 0:
            raise InvalidArgument("grant must be a positive integer.")

        if type(cost) is not int or cost < 0:
            raise InvalidArgument("cost must be a non-negative integer.")

        if grant < cost:
            raise InvalidArgument("cost must be less than grant.")

        if type(expiry) is not int or expiry <= 0:
            raise InvalidArgument("expiry must be a positive integer.")

        now = time.time()
        with self._lock:
            # Expire old token
            if token_key in self._storage:
                tokens, expire_at = self._storage[token_key]
                if now >= expire_at:
                    del self._storage[token_key]

            if token_key in self._storage:
                tokens, expire_at = self._storage[token_key]
                if tokens < cost:
                    raise InsufficientTokens("token is insufficient.")
                new_tokens = tokens - cost
                self._storage[token_key] = (new_tokens, expire_at)
                return new_tokens
            else:
                initial_tokens = grant - cost
                if initial_tokens < 0:
                    raise InsufficientTokens("token is insufficient.")
                self._storage[token_key] = (initial_tokens, now + expiry)
                return initial_tokens