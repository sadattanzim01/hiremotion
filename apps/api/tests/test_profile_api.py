import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event

Json = dict[str, Any]

# path, a valid create body, a field to update, whether it holds bullets
ITEMS = [
    ("experiences", {"company": "Acme", "title": "Engineer"}, "company", True),
    ("projects", {"name": "Engine"}, "name", True),
    ("education", {"institution": "Uni"}, "institution", True),
    ("skills", {"name": "Python"}, "name", False),
    ("certifications", {"name": "AWS Solutions Architect"}, "name", False),
    ("awards", {"title": "Dean's List"}, "title", False),
    ("volunteering", {"organization": "Code Club", "role": "Mentor"}, "organization", True),
]
CREATE = {path: body for path, body, _, _ in ITEMS}
# The dated item types are also the ones that hold bullets.
BULLET_FK = {
    "experiences": "experience_id",
    "projects": "project_id",
    "education": "education_id",
    "volunteering": "volunteering_id",
}


def ok(response: Any, code: int = 200) -> Any:
    assert response.status_code == code, response.text
    return None if code == 204 else response.json()


def make_profile(client: TestClient, **fields: Any) -> Json:
    result: Json = ok(client.post("/profiles", json={"full_name": "Ada", **fields}), 201)
    return result


def make_item(client: TestClient, profile_id: str, path: str, **fields: Any) -> Json:
    body = {**CREATE[path], **fields}
    result: Json = ok(client.post(f"/profiles/{profile_id}/{path}", json=body), 201)
    return result


def make_bullet(client: TestClient, path: str, item_id: str, text: str, **fields: Any) -> Json:
    result: Json = ok(client.post(f"/{path}/{item_id}/bullets", json={"text": text, **fields}), 201)
    return result


def make_section(client: TestClient, profile_id: str, title: str = "Publications") -> Json:
    url = f"/profiles/{profile_id}/custom-sections"
    result: Json = ok(client.post(url, json={"title": title}), 201)
    return result


def make_custom_item(client: TestClient, section_id: str, **fields: Any) -> Json:
    body = {"title": "Paper", **fields}
    result: Json = ok(client.post(f"/custom-sections/{section_id}/items", json=body), 201)
    return result


def test_profile_crud(api_client: TestClient) -> None:
    links = [{"label": "GitHub", "url": "https://github.com/ada"}]
    profile = make_profile(api_client, headline="Engineer", links=links)
    assert profile["links"] == links
    assert profile["experiences"] == []

    summaries = ok(api_client.get("/profiles"))
    assert [s["id"] for s in summaries] == [profile["id"]]
    assert "experiences" not in summaries[0]

    updated = ok(api_client.patch(f"/profiles/{profile['id']}", json={"summary": "Hi"}))
    assert updated["summary"] == "Hi"
    assert updated["headline"] == "Engineer"

    cleared = ok(api_client.patch(f"/profiles/{profile['id']}", json={"headline": None}))
    assert cleared["headline"] is None

    ok(api_client.delete(f"/profiles/{profile['id']}"), 204)
    assert api_client.get(f"/profiles/{profile['id']}").status_code == 404


def test_patch_rejects_null_for_required_fields(api_client: TestClient) -> None:
    profile = make_profile(api_client)
    response = api_client.patch(f"/profiles/{profile['id']}", json={"full_name": None})
    assert response.status_code == 422


@pytest.mark.parametrize(("path", "body", "field", "has_bullets"), ITEMS)
def test_item_crud(
    api_client: TestClient, path: str, body: Json, field: str, has_bullets: bool
) -> None:
    profile = make_profile(api_client)
    item = make_item(api_client, profile["id"], path, tags=["backend"])
    assert item["profile_id"] == profile["id"]
    assert item["tags"] == ["backend"]
    assert ("bullets" in item) is has_bullets

    updated = ok(api_client.patch(f"/{path}/{item['id']}", json={field: "Changed"}))
    assert updated[field] == "Changed"
    assert updated["tags"] == ["backend"]

    listed = ok(api_client.get(f"/profiles/{profile['id']}/{path}"))
    assert [i[field] for i in listed] == ["Changed"]

    ok(api_client.delete(f"/{path}/{item['id']}"), 204)
    assert ok(api_client.get(f"/profiles/{profile['id']}/{path}")) == []


@pytest.mark.parametrize("path", [item[0] for item in ITEMS])
def test_create_appends_and_reorder_sets_positions(api_client: TestClient, path: str) -> None:
    profile_id = make_profile(api_client)["id"]
    items = [make_item(api_client, profile_id, path) for _ in range(3)]
    assert [i["position"] for i in items] == [0, 1, 2]

    new_order = [items[2]["id"], items[0]["id"], items[1]["id"]]
    reordered = ok(api_client.put(f"/profiles/{profile_id}/{path}/order", json={"ids": new_order}))
    assert [i["id"] for i in reordered] == new_order
    assert [i["position"] for i in reordered] == [0, 1, 2]

    listed = ok(api_client.get(f"/profiles/{profile_id}/{path}"))
    assert [i["id"] for i in listed] == new_order


def test_explicit_position_is_kept(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    assert make_item(api_client, profile_id, "skills", position=7)["position"] == 7
    assert make_item(api_client, profile_id, "skills")["position"] == 8


@pytest.mark.parametrize(
    "ids",
    [
        pytest.param(lambda a, b, other: [a], id="missing"),
        pytest.param(lambda a, b, other: [a, a, b], id="duplicate"),
        pytest.param(lambda a, b, other: [a, b, other], id="foreign"),
    ],
)
def test_reorder_needs_every_child_once(api_client: TestClient, ids: Any) -> None:
    profile_id = make_profile(api_client)["id"]
    a, b = (make_item(api_client, profile_id, "skills")["id"] for _ in range(2))
    other = make_item(api_client, make_profile(api_client)["id"], "skills")["id"]

    response = api_client.put(
        f"/profiles/{profile_id}/skills/order", json={"ids": ids(a, b, other)}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "ids"]


@pytest.mark.parametrize("path", BULLET_FK)
def test_bullet_crud_and_order(api_client: TestClient, path: str) -> None:
    profile_id = make_profile(api_client)["id"]
    item_id = make_item(api_client, profile_id, path)["id"]
    first, second = (make_bullet(api_client, path, item_id, text) for text in ("one", "two"))
    assert first[BULLET_FK[path]] == item_id
    assert [first["position"], second["position"]] == [0, 1]

    updated = ok(api_client.patch(f"/bullets/{first['id']}", json={"text": "uno"}))
    assert updated["text"] == "uno"

    order = {"ids": [second["id"], first["id"]]}
    reordered = ok(api_client.put(f"/{path}/{item_id}/bullets/order", json=order))
    assert [b["text"] for b in reordered] == ["two", "uno"]

    ok(api_client.delete(f"/bullets/{second['id']}"), 204)
    item = next(
        i for i in ok(api_client.get(f"/profiles/{profile_id}/{path}")) if i["id"] == item_id
    )
    assert [b["text"] for b in item["bullets"]] == ["uno"]


def test_profile_tree_is_nested_and_ordered(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    later = make_item(api_client, profile_id, "experiences", company="Later")
    earlier = make_item(api_client, profile_id, "experiences", company="Earlier")
    order = {"ids": [earlier["id"], later["id"]]}
    ok(api_client.put(f"/profiles/{profile_id}/experiences/order", json=order))
    make_bullet(api_client, "experiences", earlier["id"], "b", position=1)
    make_bullet(api_client, "experiences", earlier["id"], "a", position=0)
    others = [path for path, *_ in ITEMS if path != "experiences"]
    for path in others:
        make_item(api_client, profile_id, path)

    tree = ok(api_client.get(f"/profiles/{profile_id}"))
    assert [e["company"] for e in tree["experiences"]] == ["Earlier", "Later"]
    assert [b["text"] for b in tree["experiences"][0]["bullets"]] == ["a", "b"]
    assert [len(tree[path]) for path in others] == [1] * len(others)


def fill_profile(client: TestClient, profile_id: str) -> None:
    for path, *_ in ITEMS:
        item = make_item(client, profile_id, path)
        if path in BULLET_FK:
            make_bullet(client, path, item["id"], "x")
    section = make_section(client, profile_id)
    for _ in range(2):
        item = make_custom_item(client, section["id"])
        make_bullet(client, "custom-items", item["id"], "x")


def count_queries(client: TestClient, url: str) -> int:
    engine: Engine = client.app.state.engine  # type: ignore[attr-defined]
    statements: list[str] = []

    def record(*args: Any) -> None:
        statements.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        ok(client.get(url))
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(statements)


@pytest.mark.parametrize(
    "url", ["/profiles/{id}", "/profiles/{id}/experiences", "/profiles/{id}/custom-sections"]
)
def test_reads_do_not_grow_with_item_count(api_client: TestClient, url: str) -> None:
    profile_id = make_profile(api_client)["id"]
    fill_profile(api_client, profile_id)
    url = url.format(id=profile_id)
    few = count_queries(api_client, url)

    for _ in range(3):
        fill_profile(api_client, profile_id)
    assert count_queries(api_client, url) == few


def test_deleting_a_profile_cascades(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    item_id = make_item(api_client, profile_id, "experiences")["id"]
    bullet_id = make_bullet(api_client, "experiences", item_id, "x")["id"]

    ok(api_client.delete(f"/profiles/{profile_id}"), 204)
    assert api_client.patch(f"/experiences/{item_id}", json={}).status_code == 404
    assert api_client.patch(f"/bullets/{bullet_id}", json={}).status_code == 404


@pytest.mark.parametrize("path", BULLET_FK)
def test_current_item_has_no_end_date(api_client: TestClient, path: str) -> None:
    profile_id = make_profile(api_client)["id"]
    response = api_client.post(
        f"/profiles/{profile_id}/{path}",
        json={**CREATE[path], "end_date": "2025", "is_current": True},
    )
    assert response.status_code == 422

    item = make_item(api_client, profile_id, path, start_date="2020-01", end_date="2024-06")
    # The check runs on the merged row, not only on the fields sent.
    response = api_client.patch(f"/{path}/{item['id']}", json={"is_current": True})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "end_date"]

    current = ok(
        api_client.patch(f"/{path}/{item['id']}", json={"is_current": True, "end_date": None})
    )
    assert current["is_current"] is True
    assert current["end_date"] is None


def test_custom_section_crud(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    section = make_section(api_client, profile_id)
    assert section["profile_id"] == profile_id
    assert section["items"] == []

    url = f"/custom-sections/{section['id']}"
    renamed = ok(api_client.patch(url, json={"title": "Talks"}))
    assert renamed["title"] == "Talks"
    assert api_client.patch(url, json={"title": None}).status_code == 422

    listed = ok(api_client.get(f"/profiles/{profile_id}/custom-sections"))
    assert [s["title"] for s in listed] == ["Talks"]

    ok(api_client.delete(url), 204)
    assert ok(api_client.get(f"/profiles/{profile_id}/custom-sections")) == []


def test_custom_sections_reorder(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    a, b = (make_section(api_client, profile_id, t)["id"] for t in ("A", "B"))
    url = f"/profiles/{profile_id}/custom-sections/order"
    reordered = ok(api_client.put(url, json={"ids": [b, a]}))
    assert [s["title"] for s in reordered] == ["B", "A"]
    tree = ok(api_client.get(f"/profiles/{profile_id}"))
    assert [s["title"] for s in tree["custom_sections"]] == ["B", "A"]


def test_custom_item_crud_order_and_bullets(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    section_id = make_section(api_client, profile_id)["id"]
    first = make_custom_item(api_client, section_id, subtitle="Journal", tags=["research"])
    second = make_custom_item(api_client, section_id, title="Second")
    assert first["section_id"] == section_id
    assert [first["position"], second["position"]] == [0, 1]
    assert first["tags"] == ["research"]

    updated = ok(api_client.patch(f"/custom-items/{first['id']}", json={"subtitle": None}))
    assert updated["subtitle"] is None
    assert updated["title"] == "Paper"

    order = {"ids": [second["id"], first["id"]]}
    reordered = ok(api_client.put(f"/custom-sections/{section_id}/items/order", json=order))
    assert [i["title"] for i in reordered] == ["Second", "Paper"]

    one, two = (make_bullet(api_client, "custom-items", first["id"], t) for t in ("one", "two"))
    assert one["custom_item_id"] == first["id"]
    bullet_order = {"ids": [two["id"], one["id"]]}
    ok(api_client.put(f"/custom-items/{first['id']}/bullets/order", json=bullet_order))

    tree = ok(api_client.get(f"/profiles/{profile_id}"))
    items = tree["custom_sections"][0]["items"]
    assert [i["title"] for i in items] == ["Second", "Paper"]
    assert [b["text"] for b in items[1]["bullets"]] == ["two", "one"]

    ok(api_client.delete(f"/custom-items/{second['id']}"), 204)
    listed = ok(api_client.get(f"/custom-sections/{section_id}/items"))
    assert [i["id"] for i in listed] == [first["id"]]


def test_custom_items_reorder_only_within_their_section(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    here, there = (make_section(api_client, profile_id, t)["id"] for t in ("Here", "There"))
    mine = make_custom_item(api_client, here)["id"]
    other = make_custom_item(api_client, there)["id"]
    response = api_client.put(f"/custom-sections/{here}/items/order", json={"ids": [mine, other]})
    assert response.status_code == 422


def test_deleting_a_custom_section_cascades(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    section_id = make_section(api_client, profile_id)["id"]
    item_id = make_custom_item(api_client, section_id)["id"]
    bullet_id = make_bullet(api_client, "custom-items", item_id, "x")["id"]

    ok(api_client.delete(f"/custom-sections/{section_id}"), 204)
    assert api_client.patch(f"/custom-items/{item_id}", json={}).status_code == 404
    assert api_client.patch(f"/bullets/{bullet_id}", json={}).status_code == 404


def test_custom_item_current_has_no_end_date(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    section_id = make_section(api_client, profile_id)["id"]
    response = api_client.post(
        f"/custom-sections/{section_id}/items",
        json={"title": "Talk", "end_date": "2025", "is_current": True},
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "end_date"]


@pytest.mark.parametrize(
    ("issue", "expiry", "valid"),
    [
        ("2024-06", "2027-06", True),
        ("2024-06", "2024-06", True),
        ("2024-06", "2024", True),
        ("2024", "2024-01", True),
        ("2024-06", "2024-05", False),
        ("2024", "2023-12", False),
    ],
)
def test_certification_cannot_expire_before_issue(
    api_client: TestClient, issue: str, expiry: str, valid: bool
) -> None:
    profile_id = make_profile(api_client)["id"]
    body = {"name": "AWS", "issue_date": issue, "expiry_date": expiry}
    response = api_client.post(f"/profiles/{profile_id}/certifications", json=body)
    assert response.status_code == (201 if valid else 422), response.text
    if not valid:
        assert response.json()["detail"][0]["loc"] == ["body", "expiry_date"]


def test_certification_expiry_is_checked_on_patch(api_client: TestClient) -> None:
    profile_id = make_profile(api_client)["id"]
    cert = make_item(api_client, profile_id, "certifications", issue_date="2024-06")
    response = api_client.patch(f"/certifications/{cert['id']}", json={"expiry_date": "2023"})
    assert response.status_code == 422


@pytest.mark.parametrize("date", ["24", "2024-13", "2024-06-01", "June 2024"])
def test_partial_dates_are_validated(api_client: TestClient, date: str) -> None:
    profile_id = make_profile(api_client)["id"]
    response = api_client.post(
        f"/profiles/{profile_id}/experiences",
        json={"company": "Acme", "title": "Engineer", "start_date": date},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/profiles/{id}", None),
        ("patch", "/profiles/{id}", {}),
        ("delete", "/profiles/{id}", None),
        ("get", "/profiles/{id}/experiences", None),
        ("post", "/profiles/{id}/skills", {"name": "Python"}),
        ("put", "/profiles/{id}/projects/order", {"ids": []}),
        ("patch", "/education/{id}", {}),
        ("delete", "/skills/{id}", None),
        ("patch", "/certifications/{id}", {}),
        ("delete", "/awards/{id}", None),
        ("post", "/volunteering/{id}/bullets", {"text": "x"}),
        ("post", "/profiles/{id}/custom-sections", {"title": "Talks"}),
        ("patch", "/custom-sections/{id}", {}),
        ("delete", "/custom-sections/{id}", None),
        ("get", "/custom-sections/{id}/items", None),
        ("post", "/custom-sections/{id}/items", {"title": "x"}),
        ("put", "/custom-sections/{id}/items/order", {"ids": []}),
        ("patch", "/custom-items/{id}", {}),
        ("delete", "/custom-items/{id}", None),
        ("post", "/custom-items/{id}/bullets", {"text": "x"}),
        ("put", "/custom-items/{id}/bullets/order", {"ids": []}),
        ("post", "/projects/{id}/bullets", {"text": "x"}),
        ("put", "/education/{id}/bullets/order", {"ids": []}),
        ("patch", "/bullets/{id}", {}),
        ("delete", "/bullets/{id}", None),
    ],
)
def test_unknown_ids_are_404(
    api_client: TestClient, method: str, path: str, body: Json | None
) -> None:
    url = path.format(id=uuid.uuid4())
    response = api_client.request(method, url, json=body)
    assert response.status_code == 404, response.text
