import os
from pathlib import Path

import pytest

from hiremotion_api.config import Settings
from hiremotion_api.storage import (
    InvalidKeyError,
    KeyNotFoundError,
    LocalStorageProvider,
    make_storage,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorageProvider:
    return LocalStorageProvider(tmp_path / "files")


async def test_round_trip(storage: LocalStorageProvider) -> None:
    assert await storage.put("compiles/a.pdf", b"%PDF-1") == "compiles/a.pdf"
    assert await storage.exists("compiles/a.pdf")
    assert await storage.get("compiles/a.pdf") == b"%PDF-1"

    await storage.put("compiles/a.pdf", b"%PDF-2")
    assert await storage.get("compiles/a.pdf") == b"%PDF-2"


async def test_missing_key(storage: LocalStorageProvider) -> None:
    assert not await storage.exists("compiles/none.pdf")
    with pytest.raises(KeyNotFoundError):
        await storage.get("compiles/none.pdf")
    with pytest.raises(KeyNotFoundError):
        await storage.get("compiles")


@pytest.mark.parametrize(
    "key",
    [
        "",
        "/etc/passwd",
        "../outside",
        "a/../../outside",
        "a/./b",
        "a//b",
        "a/",
        ".hidden",
        "a/.tmp-x",
        "a b",
        "a\\b",
        "x" * 1025,
    ],
)
async def test_rejects_bad_keys(storage: LocalStorageProvider, key: str) -> None:
    with pytest.raises(InvalidKeyError):
        await storage.put(key, b"x")
    with pytest.raises(InvalidKeyError):
        await storage.get(key)


async def test_rejects_symlinks_out_of_the_root(
    storage: LocalStorageProvider, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_bytes(b"secret")
    storage.root.mkdir(parents=True)
    (storage.root / "link").symlink_to(outside)

    with pytest.raises(InvalidKeyError):
        await storage.get("link/secret")
    with pytest.raises(InvalidKeyError):
        await storage.put("link/new", b"x")
    assert not (outside / "new").exists()


async def test_write_leaves_no_temporary_files(storage: LocalStorageProvider) -> None:
    await storage.put("compiles/a.pdf", b"x")
    assert [p.name for p in (storage.root / "compiles").iterdir()] == ["a.pdf"]


async def test_failed_write_keeps_the_old_file(
    storage: LocalStorageProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    await storage.put("compiles/a.pdf", b"old")

    def fail(*_args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match="disk full"):
        await storage.put("compiles/a.pdf", b"new")

    assert await storage.get("compiles/a.pdf") == b"old"
    assert [p.name for p in (storage.root / "compiles").iterdir()] == ["a.pdf"]


async def test_list_and_delete(storage: LocalStorageProvider) -> None:
    await storage.put("compiles/a.pdf", b"a")
    await storage.put("compiles/sub/b.pdf", b"b")
    await storage.put("documents/c.pdf", b"c")

    listed = await storage.list_objects("compiles")
    assert [item.key for item in listed] == ["compiles/a.pdf", "compiles/sub/b.pdf"]
    assert all(item.modified.tzinfo is not None for item in listed)
    assert await storage.list_objects("missing") == []

    await storage.delete("compiles/a.pdf")
    await storage.delete("compiles/a.pdf")
    assert not await storage.exists("compiles/a.pdf")
    assert await storage.exists("documents/c.pdf")


def test_make_storage_picks_the_backend(tmp_path: Path) -> None:
    storage = make_storage(Settings(_env_file=None, files_dir=tmp_path))
    assert isinstance(storage, LocalStorageProvider)
    assert storage.root == tmp_path.resolve()

    with pytest.raises(ValueError, match="unknown STORAGE_BACKEND 's3'"):
        make_storage(Settings(_env_file=None, storage_backend="s3"))
