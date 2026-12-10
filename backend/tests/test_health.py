import pytest

from recallx_api.main import app, health_check, get_privacy_safe_diagnostics, RuntimePreferencesRequest, update_runtime_preferences


def test_health_route_reports_service_status() -> None:
    route = next(route for route in app.routes if getattr(route, "path", None) == "/api/health")

    assert "GET" in route.methods
    assert health_check() == {"status": "ok", "service": "recallx-local-api"}


def test_local_api_middleware_rejects_missing_and_invalid_tokens(monkeypatch) -> None:
    from types import SimpleNamespace
    from recallx_api.main import require_local_api_token

    monkeypatch.setenv("RECALLX_API_TOKEN", "a" * 64)
    rejected = []

    async def next_response(_request):
        rejected.append("called")
        return "authorized"

    def run(coroutine):
        with pytest.raises(StopIteration) as result:
            coroutine.send(None)
        return result.value.value

    request = SimpleNamespace(method="GET", headers={})
    response = run(require_local_api_token(request, next_response))
    assert response.status_code == 401
    assert rejected == []

    request = SimpleNamespace(method="GET", headers={"authorization": "Bearer " + "b" * 64})
    response = run(require_local_api_token(request, next_response))
    assert response.status_code == 401
    assert rejected == []

    request = SimpleNamespace(method="GET", headers={"authorization": "Bearer " + "a" * 64})
    assert run(require_local_api_token(request, next_response)) == "authorized"
    assert rejected == ["called"]


def test_fastapi_lifespan_configures_and_stops_watcher_without_socket_loop(monkeypatch) -> None:
    from recallx_api import main as api

    calls = []
    original_dpi = api.text_extraction.OCR_DPI
    monkeypatch.setattr(api.text_extraction, "OCR_DPI", original_dpi)
    monkeypatch.setattr(api, "get_runtime_preferences", lambda: {"offline_mode": True, "processing_mode": "quiet"})
    monkeypatch.setattr(api, "configure_runtime", lambda **preferences: calls.append(("configure", preferences)))
    monkeypatch.setattr(api.watcher, "start", lambda: calls.append(("start", None)))
    monkeypatch.setattr(api.watcher, "stop", lambda: calls.append(("stop", None)))
    context = api.app.router.lifespan_context(api.app)

    # The lifespan body intentionally has no await points, so drive its async
    # context manager directly. This tests the real startup/shutdown hooks
    # without opening Windows asyncio's socketpair, which is denied here.
    with pytest.raises(StopIteration):
        context.__aenter__().send(None)
    assert api.text_extraction.OCR_DPI == 110
    with pytest.raises(StopIteration):
        context.__aexit__(None, None, None).send(None)

    assert [name for name, _ in calls] == ["configure", "start", "stop"]


def test_diagnostics_route_omits_local_paths_and_file_names(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "secret-location" / "recallx.sqlite3"))

    diagnostics = get_privacy_safe_diagnostics()

    assert diagnostics["indexed_file_count"] == 0
    assert "secret-location" not in repr(diagnostics)
    assert "database_path" not in diagnostics


def test_runtime_preferences_route_applies_offline_and_quiet_settings(tmp_path, monkeypatch) -> None:
    from recallx_api import main as api

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    configured = []
    monkeypatch.setattr(api, "configure_runtime", lambda **preferences: configured.append(preferences))
    monkeypatch.setattr(api.text_extraction, "OCR_DPI", 160)

    saved = update_runtime_preferences(RuntimePreferencesRequest(offline_mode=True, processing_mode="quiet"))

    assert saved == {"offline_mode": True, "processing_mode": "quiet"}
    assert configured == [saved]
    assert api.text_extraction.OCR_DPI == 110


def test_offline_mode_blocks_ollama_downloads(monkeypatch) -> None:
    from fastapi import BackgroundTasks, HTTPException
    from recallx_api import main as api

    monkeypatch.setattr(api, "get_runtime_preferences", lambda: {"offline_mode": True, "processing_mode": "balanced"})

    try:
        api.start_ollama_model_pull(BackgroundTasks())
        raise AssertionError("Offline mode should reject model downloads.")
    except HTTPException as error:
        assert error.status_code == 409
