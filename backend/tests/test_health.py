from recallx_api.main import app, health_check, get_privacy_safe_diagnostics, RuntimePreferencesRequest, update_runtime_preferences


def test_health_route_reports_service_status() -> None:
    route = next(route for route in app.routes if getattr(route, "path", None) == "/api/health")

    assert "GET" in route.methods
    assert health_check() == {"status": "ok", "service": "recallx-local-api"}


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
