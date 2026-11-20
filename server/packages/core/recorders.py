from abc import ABC, abstractmethod

class AbstractBasePOWRecorder(ABC):
    def __init__(self) -> None:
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