from recallx_api import main


def _project_file(file_id: int, folder_id: str, folder: str) -> dict:
    return {
        "file_id": file_id,
        "folder_id": folder_id,
        "folder_name": folder,
        "name": f"RecallX retrieval plan {file_id}.md",
        "relative_path": f"{folder}/note-{file_id}.md",
        "extension": "md",
        "category": "Document",
        "modified_at": "2026-12-01T12:00:00+00:00",
        "size_bytes": 100,
        "text": "RecallX semantic retrieval project planning design milestone testing roadmap.",
    }


def test_cross_folder_project_identity_survives_membership_growth(monkeypatch):
    fixtures = [
        _project_file(1, "folder-a", "Folder A"),
        _project_file(2, "folder-b", "Folder B"),
        _project_file(3, "folder-c", "Folder C"),
    ]
    monkeypatch.setattr(main, "explore_files", lambda _limit: list(fixtures))
    monkeypatch.setattr(main, "activity_timeline", lambda _limit: [])
    original = next(project for project in main.discover_projects() if project["folder_name"] == "3 folders")
    fixtures.append(_project_file(4, "folder-a", "Folder A"))
    refreshed = next(project for project in main.discover_projects() if project["folder_name"] == "3 folders")
    fixtures[2] = _project_file(3, "folder-d", "Folder D")
    moved = next(project for project in main.discover_projects() if project["file_count"] == 4)

    assert refreshed["id"] == original["id"]
    assert refreshed["file_count"] == original["file_count"] + 1
    assert moved["id"] == original["id"]
