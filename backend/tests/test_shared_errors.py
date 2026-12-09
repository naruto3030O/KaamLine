"""Shared behaviour in main.py: every error uses the contract shape {"error": {"code", "message"}}."""
from tests.a_support import client, signup_token  # noqa: F401


def test_bad_query_value_uses_contract_error_shape(client):
    h = signup_token(client)
    r = client.get("/api/employer/applications", params={"job_id": "abc"}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION" and "job_id" in r.json()["error"]["message"]


def test_non_json_body_uses_contract_error_shape(client):
    r = client.post("/api/employer/login", content=b"not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION"


def test_unknown_route_and_method_use_contract_error_shape(client):
    r = client.get("/api/employer/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    r = client.delete("/api/employer/login")
    assert r.status_code == 405 and r.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_cors_allows_only_configured_origins(client):
    ok = client.options("/api/employer/login", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    bad = client.options("/api/employer/login", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers
