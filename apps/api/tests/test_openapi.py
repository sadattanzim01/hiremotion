from pathlib import Path

from hiremotion_api.openapi import DEFAULT_OUT, build_schema, main, render_schema

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def test_committed_schema_is_current() -> None:
    assert DEFAULT_OUT.read_text(encoding="utf-8") == render_schema(build_schema()), (
        "apps/api/openapi.json is out of date. Run `cd apps/web && pnpm gen:api`."
    )


def test_operation_ids_are_unique() -> None:
    ids = [
        operation["operationId"]
        for path_item in build_schema()["paths"].values()
        for method, operation in path_item.items()
        if method in HTTP_METHODS
    ]
    assert len(ids) == len(set(ids))


def test_main_writes_schema(tmp_path: Path) -> None:
    out = tmp_path / "openapi.json"
    main(["--out", str(out)])
    assert out.read_text(encoding="utf-8") == render_schema(build_schema())
