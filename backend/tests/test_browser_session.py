import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.api.auth import router
from backend.app.database.connection import SessionLocal
from backend.app.models.browser_session import BrowserSession
from backend.app.services.browser_session import COOKIE, CSRF_COOKIE, digest


@pytest.fixture
def browser():
    app = FastAPI()
    app.include_router(router)
    with TestClient(app, base_url="https://testserver") as client:
        assert client.post("/auth/register", json={"name": "Session user",
            "email": "session@example.com", "password": "Example-password-123"}).status_code == 201
        yield client


def login(browser):
    return browser.post("/auth/session", json={"email": "session@example.com", "password": "Example-password-123"})


def test_cookie_flags_restoration_csrf_logout_and_revocation(browser):
    response = login(browser)
    assert response.status_code == 200
    assert response.json()["access_token"] == "cookie-session"
    session_cookie = next(value for value in response.headers.get_list("set-cookie") if value.startswith(COOKIE + "="))
    assert "HttpOnly" in session_cookie and "Secure" in session_cookie and "SameSite=lax" in session_cookie
    token = browser.cookies.get(COOKIE)
    assert browser.get("/auth/me").status_code == 200
    assert browser.post("/auth/logout").status_code == 403
    headers = {"X-CSRF-Token": browser.cookies.get(CSRF_COOKIE)}
    assert browser.post("/auth/logout", headers={**headers, "Origin": "https://evil.example"}).status_code == 403
    assert browser.post("/auth/logout", headers=headers).status_code == 204
    assert browser.get("/auth/me").status_code == 401
    browser.cookies.set(COOKIE, token)
    assert browser.get("/auth/me").status_code == 401


def test_expired_session_is_rejected(browser):
    login(browser)
    with SessionLocal() as db:
        session = db.get(BrowserSession, digest(browser.cookies.get(COOKIE)))
        session.expires_at = 1
        db.commit()
    assert browser.get("/auth/me").status_code == 401


def test_login_rejects_cross_origin_requests(browser):
    response = browser.post("/auth/session", headers={"Origin": "https://evil.example"},
        json={"email": "session@example.com", "password": "Example-password-123"})
    assert response.status_code == 403
    assert not browser.cookies.get(COOKIE)
