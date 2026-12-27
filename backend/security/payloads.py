"""Authenticated encryption for institutional SQLite payloads."""
import json
import os
from pathlib import Path


def load_data_key() -> bytes:
    """Read exactly 32 random bytes from an operator-mounted secret."""
    path = os.getenv("NEXUS_DATA_KEY_FILE")
    if not path or not Path(path).is_absolute():
        raise RuntimeError("Mount an absolute NEXUS_DATA_KEY_FILE for institutional storage")
    try:
        with Path(path).open("rb") as f:
            key = f.read(33)
    except OSError:
        raise RuntimeError("Institutional data key unavailable") from None
    if len(key) != 32:
        raise RuntimeError("Expected a 32-byte institutional data key")
    return key


class Payloads:
    def __init__(self, key: bytes | None):
        self.cipher = None
        if key is not None:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM

            if len(key) != 32:
                raise ValueError("Invalid key size")
            self.cipher = AESGCM(key)

    @staticmethod
    def context(fields):
        return json.dumps(["nexus-v1", *fields], separators=(",", ":")).encode()

    def seal(self, value: str, *fields: str) -> str | bytes:
        if self.cipher is None:
            return value
        nonce = os.urandom(12)
        return nonce + self.cipher.encrypt(nonce, value.encode(), self.context(fields))

    def open(self, value: str | bytes, *fields: str) -> str:
        if self.cipher is None:
            if isinstance(value, str):
                return value
            raise RuntimeError("Encrypted payload requires a key")
        if not isinstance(value, bytes):
            raise RuntimeError("Refusing unencrypted payload")
        return self.cipher.decrypt(value[:12], value[12:], self.context(fields)).decode()
