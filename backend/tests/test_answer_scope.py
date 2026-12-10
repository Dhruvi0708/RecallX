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


def test_answer_model_selection_requires_an_already_installed_local_model(monkeypatch):
    monkeypatch.setattr(main, "_LOCAL_MODEL", main._LOCAL_MODEL)
    monkeypatch.setattr(main, "local_answer_status", lambda: {
        "ollama_running": True, "models": [{"name": "small-local:latest"}],
    })
    selected = []
    monkeypatch.setattr(main, "set_answer_model_preference", selected.append)
    result = main.select_ollama_answer_model(main.AnswerModelRequest(model_name="small-local:latest"))
    assert result == {"model_name": "small-local:latest"}
    assert selected == ["small-local:latest"]
    assert main._LOCAL_MODEL == "small-local:latest"

    with pytest.raises(HTTPException) as error:
        main.select_ollama_answer_model(main.AnswerModelRequest(model_name="missing:latest"))
    assert error.value.status_code == 404


def test_answer_status_distinguishes_installed_ollama_from_a_running_service(monkeypatch):
    monkeypatch.setattr(main, "_LOCAL_MODEL", main._LOCAL_MODEL)
    monkeypatch.setattr(main, "get_answer_model_preference", lambda default: default)
    monkeypatch.setattr(main.shutil, "which", lambda _name: "C:/Ollama/ollama.exe")
    monkeypatch.setattr(main.httpx, "get", lambda *_args, **_kwargs: (_ for _ in ()).throw(main.httpx.ConnectError("offline")))
    status = main.local_answer_status()
    assert status["ollama_installed"] is True
    assert status["ollama_running"] is False
    assert status["models"] == []
