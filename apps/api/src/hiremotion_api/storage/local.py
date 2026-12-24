import asyncio
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from hiremotion_api.storage.base import (
    InvalidKeyError,
    KeyNotFoundError,
    StoredObject,
    check_key,
)

TEMP_PREFIX = ".tmp-"


class LocalStorageProvider:
    """Files under one folder, by default the hiremotion-files volume."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def path(self, key: str) -> Path:
        path = (self.root / check_key(key)).resolve()
        # resolve() follows symlinks, so this also stops a link that points outside the root.
        if not path.is_relative_to(self.root) or path == self.root:
            raise InvalidKeyError(f"invalid storage key: {key!r}")
        return path

    async def put(self, key: str, data: bytes) -> str:
        await asyncio.to_thread(self._write, self.path(key), data)
        return key

    async def get(self, key: str) -> bytes:
        try:
            return await asyncio.to_thread(self.path(key).read_bytes)
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            raise KeyNotFoundError(key) from None

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self.path(key).is_file)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.path(key).unlink, missing_ok=True)

    async def list_objects(self, prefix: str) -> list[StoredObject]:
        return await asyncio.to_thread(self._list, self.path(prefix))

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        # Write a temporary file and rename it, so readers never see half a file.
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=TEMP_PREFIX)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
            os.replace(temp, path)
        except BaseException:
            Path(temp).unlink(missing_ok=True)
            raise

    def _list(self, folder: Path) -> list[StoredObject]:
        if not folder.is_dir():
            return []
        objects = []
        for path in sorted(folder.rglob("*")):
            if path.name.startswith(TEMP_PREFIX) or not path.is_file():
                continue
            modified = datetime.fromtimestamp(path.stat().st_mtime, UTC)
            objects.append(StoredObject(path.relative_to(self.root).as_posix(), modified))
        return objects
