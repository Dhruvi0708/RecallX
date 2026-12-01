from recallx_api.main import app
from recallx_api.main import health_check


def test_health_route_reports_service_status() -> None:
    route = next(route for route in app.routes if getattr(route, "path", None) == "/api/health")

    assert "GET" in route.methods
    assert health_check() == {"status": "ok", "service": "recallx-local-api"}
