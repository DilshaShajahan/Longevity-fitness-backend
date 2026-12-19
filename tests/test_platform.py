def test_health_endpoint_is_public(anon_api, db):
    response = anon_api.get("/health/")
    assert response.status_code == 200 and response.data == {"status": "ok"}


def test_openapi_schema_lists_all_modules(anon_api, db):
    response = anon_api.get("/api/schema/", {"format": "json"})
    assert response.status_code == 200
    paths = response.json()["paths"]
    for expected in (
        "/api/v1/clients/", "/api/v1/trainers/", "/api/v1/trainer-availability/", "/api/v1/sessions/",
        "/api/v1/sessions/{id}/cancel/", "/api/v1/assessments/", "/api/v1/assessments/{id}/report/",
        "/api/v1/assessments/{id}/report/download/", "/api/v1/device-readings/", "/api/v1/auth/token/",
    ):
        assert expected in paths, expected


def test_swagger_ui_is_served(anon_api, db):
    assert anon_api.get("/api/docs/").status_code == 200


def test_obtain_token_flow(anon_api, user):
    user.set_password("a-test-only-password")
    user.save()
    response = anon_api.post("/api/v1/auth/token/", {"username": user.username, "password": "a-test-only-password"})
    assert response.status_code == 200
    anon_api.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
    assert anon_api.get("/api/v1/clients/").status_code == 200
    assert anon_api.post("/api/v1/auth/token/", {"username": user.username, "password": "wrong"}).status_code == 400
