from dataclasses import dataclass
from enum import Enum
from typing import Self

from .exceptions import Malformed
from .converters import base64url_to_bytes, bytes_to_base64url

import json

class HashAlgorithm(Enum):
    SHA256 = 1
    SHA512 = 2

@dataclass
class POWOptions:
    challenge: bytes
    nonceMinSize: int
    nonceMaxSize: int
    difficulty: int
    timein: int     # Signer.min_age 
    timeout: int    # Signer.max_age
    signingTime: int
    algorithm: HashAlgorithm
    signature: bytes

    @classmethod
    def from_json(cls, pow_options_json: str | dict) -> Self:
        if isinstance(pow_options_json, str):
            try:
                pow_options_json = json.loads(pow_options_json)
            except json.JSONDecodeError:
                raise Malformed()

        if not isinstance(pow_options_json, dict):
            raise Malformed()

        try:
            return cls(
                challenge = base64url_to_bytes(pow_options_json['challenge']),
                nonceMinSize = pow_options_json['nonceMinSize'],
                nonceMaxSize = pow_options_json['nonceMaxSize'],
                difficulty = pow_options_json['difficulty'],
                timein = pow_options_json['timein'],
                timeout = pow_options_json['timeout'],
                signingTime = pow_options_json['signingTime'],
                algorithm = HashAlgorithm(pow_options_json['algorithm']),
                signature = base64url_to_bytes(pow_options_json['signature'])
            )
        except (KeyError, ValueError, TypeError, Malformed):
            raise Malformed()

    def to_dict(self) -> dict:
        return {
            "challenge": bytes_to_base64url(self.challenge),
            "nonceMinSize": self.nonceMinSize,
            "nonceMaxSize": self.nonceMaxSize,
            "difficulty": self.difficulty,
            "timein": self.timein,
            "timeout": self.timeout,
            "signingTime": self.signingTime,
            "algorithm": self.algorithm.value,
            "signature": bytes_to_base64url(self.signature),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


class POWRequestStatusCode(Enum):
    SUGGESTED = 200
    REQUIRED = 400


@dataclass
class POWRequest:
    options: POWOptions
    status: POWRequestStatusCode

    @classmethod
    def from_json(cls, pow_request_json: str | dict) -> Self:
        if isinstance(pow_request_json, str):
            try:
                pow_request_json = json.loads(pow_request_json)
            except json.JSONDecodeError:
                raise Malformed()

        if not isinstance(pow_request_json, dict):
            raise Malformed()

        try:
            pow_options_json = pow_request_json['options']
            return cls(
                options = POWOptions.from_json(pow_options_json),
                status = POWRequestStatusCode(pow_request_json['status'])
            )
        except (KeyError, ValueError, TypeError, Malformed):
            raise Malformed()

    def to_json(self) -> str:
        return json.dumps({
            'options': self.options.to_dict(),
            'status': self.status.value
        })


@dataclass
class POWResponse:
    options: POWOptions
    nonce: bytes

    @classmethod
    def from_json(cls, pow_response_json: str | dict) -> Self:
        if isinstance(pow_response_json, str):
            try:
                pow_response_json = json.loads(pow_response_json)
            except json.JSONDecodeError:
                raise Malformed()

        if not isinstance(pow_response_json, dict):
            raise Malformed()

        try:
            pow_options_json = pow_response_json['options']
            return cls(
                options = POWOptions.from_json(pow_options_json),
                nonce = base64url_to_bytes(pow_response_json['nonce'])
            )
        except (KeyError, ValueError, TypeError, Malformed):
            raise Malformed()


    def to_json(self) -> str:
        return json.dumps({
            'options': self.options.to_dict(),
            'nonce': bytes_to_base64url(self.nonce)
        })