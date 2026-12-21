"""Smoke-test the local Docker Compose Supabase Auth service through FastAPI."""

import secrets
import httpx

credentials = {
    "email": f"test-{secrets.token_hex(10)}@example.org",
    "password": secrets.token_urlsafe(24),
}
with httpx.Client(
    base_url="http://127.0.0.1:8000/api/", headers={"X-Twiggy": "web"}
) as client:
    assert (
        client.post("auth/signup", json=credentials).raise_for_status().json()["status"]
        == "signed_in"
    )
    profile = client.get("profile").raise_for_status().json()
    assert profile.pop("kind") == "member"
    profile.update(city="Delhi", diet="jain", address="Test Lane")
    client.put("profile", json=profile).raise_for_status()
    client.post("auth/logout").raise_for_status()
    assert client.get("profile").status_code == 401
    client.post("auth/login", json=credentials).raise_for_status()
    assert client.get("profile").json() == dict(profile, kind="member")
    client.post("auth/logout").raise_for_status()
print("Signup, profile persistence, logout and login passed")
