from tests.integration.conftest import new_client


async def test_register_login_and_me(alice):
    me = (await alice.client.get("/v1/auth/me")).json()
    assert me["user"]["email"] == "alice@example.com"
    assert me["workspaces"][0]["role"] == "owner"

    async with new_client() as client:
        ok = await client.post(
            "/v1/auth/login", json={"email": "ALICE@example.com", "password": "correct-horse"}
        )
        bad = await client.post(
            "/v1/auth/login", json={"email": "alice@example.com", "password": "nope-nope"}
        )
        unknown = await client.post(
            "/v1/auth/login", json={"email": "who@example.com", "password": "nope-nope"}
        )
    assert ok.status_code == 200
    assert bad.status_code == unknown.status_code == 401
    assert bad.json()["detail"] == unknown.json()["detail"]
    assert bad.headers["content-type"] == "application/problem+json"


async def test_duplicate_email_is_rejected(alice):
    async with new_client() as client:
        response = await client.post(
            "/v1/auth/register", json={"email": "Alice@Example.com", "password": "correct-horse"}
        )
    assert response.status_code == 409


async def test_validation_errors_never_echo_the_password():
    async with new_client() as client:
        response = await client.post(
            "/v1/auth/register", json={"email": "x@example.com", "password": "zq7!x"}
        )
    assert response.status_code == 422
    assert "zq7!x" not in response.text


async def test_refresh_rotates_and_reuse_revokes_the_whole_family(alice):
    stolen = alice.client.cookies["docflow_refresh"]

    rotated = await alice.client.post("/v1/auth/refresh")
    assert rotated.status_code == 200
    latest = alice.client.cookies["docflow_refresh"]
    assert latest != stolen

    async with new_client() as attacker:
        attacker.cookies.set("docflow_refresh", stolen)
        assert (await attacker.post("/v1/auth/refresh")).status_code == 401

    # The legitimate user's newer token is now dead too: they must sign in again.
    assert (await alice.client.post("/v1/auth/refresh")).status_code == 401


async def test_logout_revokes_the_refresh_token(alice):
    token = alice.client.cookies["docflow_refresh"]
    assert (await alice.client.post("/v1/auth/logout")).status_code == 204
    async with new_client() as client:
        client.cookies.set("docflow_refresh", token)
        assert (await client.post("/v1/auth/refresh")).status_code == 401


async def test_missing_and_forged_tokens_are_rejected():
    async with new_client() as client:
        assert (await client.get("/v1/documents")).status_code == 401
        forged = await client.get("/v1/documents", headers={"Authorization": "Bearer abc.def.ghi"})
    assert forged.status_code == 401
