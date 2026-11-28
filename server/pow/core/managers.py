import time, secrets, struct, hmac, hashlib, logging

from dataclasses import dataclass, field
from typing import Any

from ..helpers.exceptions import BadNonce, InvalidArgument, BadOptions, InsufficientTokens
from ..helpers.converters import bytes_to_base64url
from ..helpers.structs import PowOptions, PowResponse, HashAlgorithm
from ..helpers.get_hash import get_hash
from .stores import AbstractBasePowTokenStore, PowTokenStoreLocMem

logger = logging.getLogger(__name__)

@dataclass
class PowManager:
    """
    Args:
        key: Non-empty secret key used to sign new challenge options and
            verify their signatures with HMAC-SHA256.
        fallback_keys: Previous signing keys accepted during verification
            to support key rotation. Pass a list of non-empty byte strings
            or `None` if there are no previous keys.
        algorithm: Hash algorithm used to compute the proof-of-work digest.
            Defaults to `HashAlgorithm.SHA256`.
        difficulty: Required number of leading zero bits in the proof-of-work
            digest. Must be between 1 and the digest size in bits. Defaults to 20.
        nonce_max_len: Maximum accepted nonce length in bytes, inclusive.
            Must be greater than `nonce_min_len` and at most 8. Defaults to 7.
        nonce_min_len: Minimum accepted nonce length in bytes, inclusive.
            Must be between 1 and 7. Defaults to 1.
        challenge_timeout: Maximum challenge age in seconds, measured from
            signing. Must be between 1 and 604799 (1 week). Defaults to 1800.
        challenge_timein: Minimum challenge age in seconds before a response
            is accepted. Must be at least 0 and less than `challenge_timeout`.
            Defaults to 3.
        challenge_len: Number of random bytes in each generated challenge.
            Must be positive. Defaults to 32.
        token_grant: Default initial token budget for a valid response.
            Must be positive. Defaults to 5.
        token_cost: Default number of tokens consumed per successful
            verification. Must be non-negative. Defaults to 1.
    """
    key: bytes = field(init=False)
    keys: tuple[bytes, ...] = field(init=False)
    algorithm: HashAlgorithm
    difficulty: int
    nonce_max_len: int
    nonce_min_len: int
    challenge_timeout: int
    challenge_timein: int
    challenge_len: int
    token_grant: int
    token_cost: int

    token_store: AbstractBasePowTokenStore | None = field(default=None, init=False, repr=False)
    _finalized: bool = field(default=False, init=False, repr=False)

    @property
    def _token_store(self) -> AbstractBasePowTokenStore:
        self._ensure_finalized()
        return self.token_store  # type: ignore[return-value]


    def _ensure_finalized(self) -> None:
        if not self._finalized or self.token_store is None:
            raise RuntimeError("PowManager is not finalized.")


    def __setattr__(self, name: str, value: Any) -> None:
        if self._finalized:
            raise AttributeError("PowManager is immutable.")
        object.__setattr__(self, name, value)


    def __init__(
        self, 
        key: bytes,
        fallback_keys: list[bytes] | None = None,
        algorithm: HashAlgorithm = HashAlgorithm.SHA256,
        difficulty: int = 20,   # Recommended to set 20
        nonce_max_len: int = 7,
        nonce_min_len: int = 1,
        challenge_timeout: int = 1800,
        challenge_timein: int = 3,  # Recommended to set 3 for normalization
        challenge_len: int = 32,
        token_grant: int = 5,
        token_cost: int = 1,
    ):
        if not isinstance(key, bytes) or not key:
            raise InvalidArgument('key must be bytes.')
        object.__setattr__(self, "key", key)

        if fallback_keys is not None and (
            not isinstance(fallback_keys, list) 
            or not all(isinstance(f_key, bytes) and f_key for f_key in fallback_keys)
        ):
            raise InvalidArgument('fallback_keys must be a list of bytes.')
        object.__setattr__(self, "keys", [key] + (fallback_keys or []))
        
        if not isinstance(algorithm, HashAlgorithm):
            raise InvalidArgument('algorithm must be HashAlgorithm object.')
        object.__setattr__(self, "algorithm", algorithm)

        max_bits = {
            HashAlgorithm.SHA256: 256,
            HashAlgorithm.SHA512: 512
        }
        max_difficulty = max_bits.get(self.algorithm, 256)

        if type(difficulty) is not int or difficulty <= 0:
            raise InvalidArgument('difficulty must be positive integer.')
        if difficulty > max_difficulty:
            raise InvalidArgument(f'difficulty must be less than or equal to {max_difficulty} for {self.algorithm.name}.')
        object.__setattr__(self, "difficulty", difficulty)

        if type(nonce_min_len) is not int or nonce_min_len <= 0 or nonce_min_len >= 8:
            raise InvalidArgument('nonce_min_len must be integer greater than 0, less than 8.')
        object.__setattr__(self, "nonce_min_len", nonce_min_len)

        if type(nonce_max_len) is not int or nonce_max_len <= self.nonce_min_len or nonce_max_len >= 9:
            raise InvalidArgument('nonce_max_len must be integer greater than nonce_min_len, less than 9.')
        object.__setattr__(self, "nonce_max_len", nonce_max_len)

        if type(challenge_timeout) is not int or not (0 < challenge_timeout and challenge_timeout < 604800):
            raise InvalidArgument('challenge_timeout must be positive integer, less than 604800.')
        object.__setattr__(self, "challenge_timeout", challenge_timeout)

        if type(challenge_timein) is not int or not (0 <= challenge_timein and challenge_timein < self.challenge_timeout):
            raise InvalidArgument('challenge_timein must be 0 or positive integer, less than challenge_timeout.')
        object.__setattr__(self, "challenge_timein", challenge_timein)

        if type(challenge_len) is not int or not challenge_len > 0:
            raise InvalidArgument('challenge_len must be a positive integer.')
        object.__setattr__(self, "challenge_len", challenge_len)

        if type(token_grant) is not int or not token_grant > 0:
            raise InvalidArgument('token_grant must be a positive integer.')
        object.__setattr__(self, "token_grant", token_grant)

        if type(token_cost) is not int or token_cost < 0:
            raise InvalidArgument('token_cost must be a non-negative integer.')
        object.__setattr__(self, "token_cost", token_cost)

        object.__setattr__(self, "token_store", None)
        object.__setattr__(self, "_finalized", False)


    def finalize(self, token_store: AbstractBasePowTokenStore) -> None:
        if self._finalized:
            raise RuntimeError("PowManager is already finalized.")

        if not isinstance(token_store, AbstractBasePowTokenStore):
            raise InvalidArgument("token_store must be an instance of AbstractBasePowTokenStore.")

        if isinstance(token_store, PowTokenStoreLocMem):
            logger.warning("PowManager.finalize(): PowTokenStoreLocMem is highly discouraged to use in production.")

        object.__setattr__(self, "token_store", token_store)
        object.__setattr__(self, "_finalized", True)


    def generate_options(self) -> PowOptions:
        challenge = secrets.token_bytes(self.challenge_len)
        signing_time = int(time.time())
        message = (
            challenge
            + struct.pack(">B", self.nonce_min_len)
            + struct.pack(">B", self.nonce_max_len)
            + struct.pack(">H", self.difficulty)
            + struct.pack(">Q", self.challenge_timein)
            + struct.pack(">Q", self.challenge_timeout)
            + struct.pack(">Q", signing_time)
            + struct.pack(">B", self.algorithm.value)
        )

        signature = hmac.new(
            self.key,
            message,
            hashlib.sha256      # Format sha256 ensures that the length of the generated bytes is always 32.
        ).digest()

        return PowOptions(
            challenge=challenge,
            nonceMinSize=self.nonce_min_len,
            nonceMaxSize=self.nonce_max_len,
            difficulty=self.difficulty,
            timein=self.challenge_timein,
            timeout=self.challenge_timeout,
            signingTime=signing_time,
            algorithm=self.algorithm,
            signature=signature
        )


    def verify_response(
        self, 
        response: PowResponse,
        token_grant: int | None = None,
        token_cost: int | None = None
    ) -> int:
        """
        Arguments:
            `response`: 

        Returns:
            remaining tokens

        Raises:
            `BadNonce`:
            `BadOptions`
        """
        # validate args
        if not isinstance(response, PowResponse):
            raise InvalidArgument("response must be an instance of PowResponse.")

        if token_grant is None:
            token_grant = self.token_grant
        elif type(token_grant) is not int or token_grant <= 0:
            raise InvalidArgument("grant must be a positive integer.")

        if token_cost is None:
            token_cost = self.token_cost
        elif type(token_cost) is not int or token_cost < 0:
            raise InvalidArgument('cost must be a non-negative integer.')

        if token_grant < token_cost:
            raise InvalidArgument("cost must not exceed grant.")
        
        # verify options
        options = response.options
        current_time = int(time.time())
        age = current_time - options.signingTime

        if options.timeout < age or age < options.timein:
            raise BadOptions('Given challenge is expired.')
        
        expiry = options.timeout - age + 1

        message = (
            options.challenge
            + struct.pack(">B", options.nonceMinSize)
            + struct.pack(">B", options.nonceMaxSize)
            + struct.pack(">H", options.difficulty)
            + struct.pack(">Q", options.timein)
            + struct.pack(">Q", options.timeout)
            + struct.pack(">Q", options.signingTime)
            + struct.pack(">B", options.algorithm.value)
        )

        for key in self.keys:
            expected_signature = hmac.new(key, message, hashlib.sha256).digest()
            if hmac.compare_digest(options.signature, expected_signature):
                break
        else:
            raise BadOptions('Signature mismatch.')

        # verify nonce
        if self.nonce_min_len > len(response.nonce) or len(response.nonce) > self.nonce_max_len:
            raise BadNonce(f"The length of nonce must be greater than or equal to {self.nonce_min_len}, less than or equal to {self.nonce_max_len}.")

        # verify digest
        algorithm = get_hash(options.algorithm)
        digest = algorithm(options.challenge + response.nonce).digest()

        required_zero_bytes = options.difficulty // 8
        required_zero_bits = options.difficulty % 8

        for i in range(required_zero_bytes):
            if digest[i] != 0:
                raise BadNonce("Given nonce doesn't produce expected digest.")

        if required_zero_bits > 0:
            mask = (0xFF << (8 - required_zero_bits)) & 0xFF
            if (digest[required_zero_bytes] & mask) != 0:
                raise BadNonce("Given nonce doesn't produce expected digest.")

        # verify token (replay)
        token_key = f"pow_response:{bytes_to_base64url(response.options.challenge + response.nonce)}"

        try:
            return self._token_store.consume_token(token_key, token_grant, token_cost, expiry)
        except InsufficientTokens:
            raise BadNonce('Given nonce has already been used.')