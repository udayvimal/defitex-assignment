import pytest


@pytest.mark.django_db
def test_spa_routes_serve_index(client, settings, tmp_path):
    (tmp_path / "index.html").write_text("<div id=root></div>")
    settings.FRONTEND_DIST = tmp_path
    for url in ("/", "/candidates", "/policies?clause=3"):
        response = client.get(url)
        assert response.status_code == 200
        assert b"<div id=root>" in b"".join(response.streaming_content)


@pytest.mark.django_db
def test_api_only_deploy_explains_itself(client, settings, tmp_path):
    settings.FRONTEND_DIST = tmp_path
    response = client.get("/")
    assert response.status_code == 404
    assert b"/health" in response.content and b"run.py" in response.content


@pytest.mark.django_db
def test_api_routes_are_not_swallowed_by_spa(client):
    assert client.get("/api/health/").json()["status"] == "ok"
    assert client.get("/api/nope/").status_code == 404
