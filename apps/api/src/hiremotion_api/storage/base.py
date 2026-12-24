import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

# One key segment. Segments can't start with a dot, which keeps "." and ".." out and leaves
# dot names free for a backend's own temporary files.
SEGMENT = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]{0,254}$")
MAX_KEY_LENGTH = 1024


class StorageError(Exception):
    pass


class InvalidKeyError(StorageError, ValueError):
    pass


class KeyNotFoundError(StorageError, KeyError):
    pass


def check_key(key: str) -> str:
    """A key is "/"-separated segments of letters, digits, ".", "_" and "-"."""
    if not key or len(key) > MAX_KEY_LENGTH:
        raise InvalidKeyError(f"invalid storage key: {key!r}")
    if not all(SEGMENT.match(part) for part in key.split("/")):
        raise InvalidKeyError(f"invalid storage key: {key!r}")
    return key


@dataclass(frozen=True)
class StoredObject:
    key: str
    modified: datetime


class StorageProvider(Protocol):
    async def put(self, key: str, data: bytes) -> str:
        """Store data under key, replacing any old value. Returns the key."""
        ...

    async def get(self, key: str) -> bytes:
        """Raises KeyNotFoundError if nothing is stored under key."""
        ...

    async def exists(self, key: str) -> bool: ...

    async def delete(self, key: str) -> None:
        """Does nothing if the key is not there."""
        ...

    async def list_objects(self, prefix: str) -> list[StoredObject]:
        """Every object whose key starts with prefix + "/"."""
        ...
