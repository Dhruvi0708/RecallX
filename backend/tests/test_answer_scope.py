import pytest
from fastapi import HTTPException

from recallx_api import main


def test_ask_your_files_resolves_saved_project_scope_and_intersects_selected_files(monkeypatch):
    monkeypatch.setattr(main, "get_curated_projects", lambda: [
        {"id": "project:alpha", "members": [8, 3, 8, 11], "missing_members": ["gone.txt"]},
    ])
    request = main.AnswerRequest(query="find the decision", project_id="project:alpha", file_ids=[3, 11, 19])
    assert main._answer_scope_file_ids(request) == [3, 11]


def test_ask_your_files_keeps_a_saved_project_scope_empty_instead_of_falling_back_to_all_files(monkeypatch):
    monkeypatch.setattr(main, "get_curated_projects", lambda: [{"id": "empty", "members": [], "missing_members": []}])
    request = main.AnswerRequest(query="what changed?", project_id="empty")
    assert main._answer_scope_file_ids(request) == []


def test_ask_your_files_rejects_a_stale_saved_project_scope(monkeypatch):
    monkeypatch.setattr(main, "get_curated_projects", lambda: [])
    request = main.AnswerRequest(query="find the note", project_id="removed-project")
    with pytest.raises(HTTPException) as error:
        main._answer_scope_file_ids(request)
    assert error.value.status_code == 404
