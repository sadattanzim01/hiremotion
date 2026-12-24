"""File storage behind the StorageProvider interface from docs/SPEC.md section 5."""

from collections.abc import Callable

from hiremotion_api.config import Settings
from hiremotion_api.storage.base import (
    InvalidKeyError,
    KeyNotFoundError,
    StorageError,
    StorageProvider,
    StoredObject,
    check_key,
)
from hiremotion_api.storage.local import LocalStorageProvider

# Picked by STORAGE_BACKEND. The plugin registry (v0.2) replaces this map.
BACKENDS: dict[str, Callable[[Settings], StorageProvider]] = {
    "local": lambda settings: LocalStorageProvider(settings.files_dir),
}


def make_storage(settings: Settings) -> StorageProvider:
    try:
        factory = BACKENDS[settings.storage_backend]
    except KeyError:
        known = ", ".join(sorted(BACKENDS))
        raise ValueError(
            f"unknown STORAGE_BACKEND {settings.storage_backend!r}; expected one of: {known}"
        ) from None
    return factory(settings)


__all__ = [
    "BACKENDS",
    "InvalidKeyError",
    "KeyNotFoundError",
    "LocalStorageProvider",
    "StorageError",
    "StorageProvider",
    "StoredObject",
    "check_key",
    "make_storage",
]
