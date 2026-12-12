def test_health_ok(api_client, settings):
    settings.APPLINK_MODE = "mock"
    res = api_client.get("/api/health/")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["applink_mode"] == "mock"
    assert body["time"].endswith("+06:00")
