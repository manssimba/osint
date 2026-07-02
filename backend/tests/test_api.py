from datetime import datetime, timezone

from sqlalchemy import select

from app.ingest import insert_items
from app.models import Source
from app.sources.base import RawItem


async def _create_conflict(client) -> int:
    resp = await client.post(
        "/api/conflicts", json={"slug": "ukraine-russia", "name": "Russia-Ukraine War"}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _create_source(client, conflict_id: int, **overrides) -> dict:
    payload = {
        "conflict_id": conflict_id,
        "type": "telegram_web",
        "identifier": "@testchannel",
        "name": "Test Channel",
    }
    payload.update(overrides)
    resp = await client.post("/api/sources", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


RAW_ITEMS = [
    RawItem(
        external_id="101",
        original_text="Сили оборони України знищили ворожий склад боєприпасів у Донецькій області.",
        url="https://t.me/testchannel/101",
        published_at=datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc),
    ),
    RawItem(
        external_id="102",
        original_text="Ukrainian defence forces destroyed an ammunition depot overnight.",
        url="https://t.me/testchannel/102",
        published_at=datetime(2026, 7, 1, 11, 0, tzinfo=timezone.utc),
    ),
]


class TestConflicts:
    async def test_create_and_list(self, client):
        await _create_conflict(client)
        resp = await client.get("/api/conflicts")
        assert resp.status_code == 200
        assert [c["slug"] for c in resp.json()] == ["ukraine-russia"]

    async def test_duplicate_slug_rejected(self, client):
        await _create_conflict(client)
        resp = await client.post(
            "/api/conflicts", json={"slug": "ukraine-russia", "name": "dup"}
        )
        assert resp.status_code == 409


class TestSources:
    async def test_telegram_handle_normalized(self, client):
        conflict_id = await _create_conflict(client)
        source = await _create_source(client, conflict_id, identifier="https://t.me/s/SomeChannel")
        assert source["identifier"] == "SomeChannel"

    async def test_duplicate_source_rejected(self, client):
        conflict_id = await _create_conflict(client)
        await _create_source(client, conflict_id)
        resp = await client.post(
            "/api/sources",
            json={
                "conflict_id": conflict_id,
                "type": "telegram_web",
                "identifier": "testchannel",
            },
        )
        assert resp.status_code == 409

    async def test_mtproto_rejected_without_credentials(self, client):
        conflict_id = await _create_conflict(client)
        resp = await client.post(
            "/api/sources",
            json={
                "conflict_id": conflict_id,
                "type": "telegram_mtproto",
                "identifier": "somechannel",
            },
        )
        assert resp.status_code == 400
        assert "TELEGRAM_API_ID" in resp.json()["detail"]

    async def test_poll_now_clears_last_polled(self, client, db_session):
        conflict_id = await _create_conflict(client)
        source = await _create_source(client, conflict_id)
        resp = await client.post(f"/api/sources/{source['id']}/poll")
        assert resp.status_code == 200
        row = (
            await db_session.execute(select(Source).where(Source.id == source["id"]))
        ).scalar_one()
        assert row.last_polled_at is None

    async def test_update_and_delete(self, client):
        conflict_id = await _create_conflict(client)
        source = await _create_source(client, conflict_id)
        resp = await client.patch(
            f"/api/sources/{source['id']}", json={"enabled": False}
        )
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False
        resp = await client.delete(f"/api/sources/{source['id']}")
        assert resp.status_code == 204


class TestItems:
    async def _seed_items(self, client, db_session) -> dict:
        conflict_id = await _create_conflict(client)
        source_data = await _create_source(client, conflict_id)
        source = (
            await db_session.execute(select(Source).where(Source.id == source_data["id"]))
        ).scalar_one()
        inserted = await insert_items(db_session, source, RAW_ITEMS)
        await db_session.commit()
        assert inserted == 2
        return source_data

    async def test_dedupe_on_reinsert(self, client, db_session):
        source_data = await self._seed_items(client, db_session)
        source = (
            await db_session.execute(select(Source).where(Source.id == source_data["id"]))
        ).scalar_one()
        inserted = await insert_items(db_session, source, RAW_ITEMS)
        await db_session.commit()
        assert inserted == 0

    async def test_language_detection_sets_status(self, client, db_session):
        await self._seed_items(client, db_session)
        resp = await client.get("/api/items")
        items = {i["external_id"]: i for i in resp.json()["items"]}
        assert items["101"]["original_lang"] == "uk"
        assert items["101"]["translation_status"] == "pending"
        assert items["102"]["original_lang"] == "en"
        assert items["102"]["translation_status"] == "skipped"

    async def test_newest_first_and_filters(self, client, db_session):
        await self._seed_items(client, db_session)
        resp = await client.get("/api/items")
        assert [i["external_id"] for i in resp.json()["items"]] == ["102", "101"]

        resp = await client.get("/api/items", params={"lang": "uk"})
        assert [i["external_id"] for i in resp.json()["items"]] == ["101"]

        resp = await client.get("/api/items", params={"translation_status": "skipped"})
        assert [i["external_id"] for i in resp.json()["items"]] == ["102"]

    async def test_full_text_search(self, client, db_session):
        await self._seed_items(client, db_session)
        resp = await client.get("/api/items", params={"q": "боєприпасів"})
        assert [i["external_id"] for i in resp.json()["items"]] == ["101"]
        resp = await client.get("/api/items", params={"q": "ammunition"})
        assert [i["external_id"] for i in resp.json()["items"]] == ["102"]

    async def test_pagination_cursor(self, client, db_session):
        await self._seed_items(client, db_session)
        resp = await client.get("/api/items", params={"limit": 1})
        page = resp.json()
        assert len(page["items"]) == 1
        assert page["next_cursor"] == 1
        resp = await client.get("/api/items", params={"limit": 1, "cursor": 1})
        page2 = resp.json()
        assert page2["items"][0]["external_id"] != page["items"][0]["external_id"]

    async def test_retranslate(self, client, db_session):
        await self._seed_items(client, db_session)
        resp = await client.get("/api/items", params={"lang": "en"})
        item_id = resp.json()["items"][0]["id"]
        resp = await client.post(f"/api/items/{item_id}/retranslate")
        assert resp.status_code == 200
        resp = await client.get("/api/items", params={"translation_status": "pending"})
        assert item_id in [i["id"] for i in resp.json()["items"]]


class TestStats:
    async def test_stats(self, client, db_session):
        conflict_id = await _create_conflict(client)
        source_data = await _create_source(client, conflict_id)
        source = (
            await db_session.execute(select(Source).where(Source.id == source_data["id"]))
        ).scalar_one()
        await insert_items(db_session, source, RAW_ITEMS)
        await db_session.commit()

        resp = await client.get("/api/stats")
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["total_items"] == 2
        assert stats["items_last_24h"] == 2
        assert stats["active_sources"] == 1
        assert stats["pending_translations"] == 1
        assert stats["by_source"][0]["item_count"] == 2
