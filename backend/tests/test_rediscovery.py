from datetime import datetime as RealDateTime, timezone

from recallx_api import main


def test_rediscovery_is_deterministic_diverse_and_explains_local_evidence(monkeypatch):
    now = RealDateTime(2026, 12, 10, 12, tzinfo=timezone.utc)

    class FrozenDateTime(RealDateTime):
        @classmethod
        def now(cls, tz=None):
            return now if tz else now.replace(tzinfo=None)

    def item(file_id, name, folder, date, text):
        return {"file_id": file_id, "folder_id": folder, "folder_name": folder, "name": name,
                "relative_path": name, "extension": "TXT", "category": "Document", "size_bytes": 128,
                "modified_at": date, "text": text}

    documents = [
        item(1, "orbit-archive.txt", "A", "2020-01-05T00:00:00+00:00", "Orion telescope mission funding proposal"),
        item(2, "orbit-today.txt", "B", "2025-12-10T00:00:00+00:00", "Orion telescope mission launch plan"),
        item(3, "orbit-recent.txt", "C", "2026-12-01T00:00:00+00:00", "Orion telescope launch mission schedule"),
        item(4, "weekly-a.txt", "A", "2026-11-20T00:00:00+00:00", "Quarterly budget planning forecast"),
        item(5, "weekly-b.txt", "A", "2026-11-19T00:00:00+00:00", "Customer research interview notes"),
        item(6, "weekly-c.txt", "B", "2026-11-18T00:00:00+00:00", "Product launch roadmap priorities"),
        item(7, "weekly-d.txt", "C", "2026-11-17T00:00:00+00:00", "Design system accessibility review"),
        item(8, "weekly-e.txt", "D", "2026-11-16T00:00:00+00:00", "Hiring plan and candidate pipeline"),
        item(9, "missing.txt", "E", "2019-01-04T00:00:00+00:00", "Orion telescope missing document references"),
    ]
    monkeypatch.setattr(main, "datetime", FrozenDateTime)
    monkeypatch.setattr(main, "explore_files", lambda _limit: documents)
    monkeypatch.setattr(main, "get_indexed_file_path", lambda file_id: None if file_id == 9 else (f"C:/fixture/{file_id}.txt", ".txt"))
    monkeypatch.setattr(main, "get_file_annotations", lambda: [
        {"file_id": 4, "name": "weekly-a.txt", "pinned": True, "tags": ["research"], "note": "customer research"},
    ])
    monkeypatch.setattr(main, "get_curated_projects", lambda: [
        {"id": "p1", "name": "Orion", "members": [1, 3]},
    ])
    monkeypatch.setattr(main, "activity_timeline", lambda _limit: [
        {"file_id": 3, "event_type": "modified", "observed_at": "2026-12-09T00:00:00+00:00"},
    ])

    result = main.discover_rediscovery()
    assert [item["file_id"] for item in result["on_this_day"]] == [2]
    assert 2 not in {item["file_id"] for item in result["forgotten"]}
    assert result["connections"]
    assert "Orion" in result["connections"][0]["explanation"]
    assert "Not updated" in result["forgotten"][0]["explanation"]
    weekly_ids = [item["file_id"] for item in result["weekly"]]
    assert len(weekly_ids) == len(set(weekly_ids)) == 5
    assert len({item["folder_name"] for item in result["weekly"]}) == 4
    assert all(item["explanation"] for item in result["weekly"])
    assert 4 not in weekly_ids  # pinned memories are already saved, not new picks
    assert 9 not in {item["file_id"] for item in result["forgotten"]}
