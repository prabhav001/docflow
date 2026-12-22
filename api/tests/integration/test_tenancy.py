"""A user in one workspace must not be able to see or touch another's data."""

import pytest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/documents/{id}"),
        ("DELETE", "/v1/documents/{id}"),
        ("POST", "/v1/documents/{id}/retry"),
        ("POST", "/v1/uploads/{id}/complete"),
    ],
)
async def test_other_tenants_documents_are_404(alice, bob, method, path):
    document_id = await alice.upload()
    response = await bob.client.request(method, path.format(id=document_id))
    assert response.status_code == 404
    assert (await alice.client.get(f"/v1/documents/{document_id}")).status_code == 200


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/v1/documents", None),
        ("GET", "/v1/search?q=report", None),
        (
            "POST",
            "/v1/uploads",
            {
                "filename": "a.pdf",
                "size_bytes": 10,
                "content_type": "application/pdf",
                "sha256": "a" * 64,
            },
        ),
    ],
)
async def test_naming_another_workspace_is_404(alice, bob, method, path, body):
    response = await bob.client.request(
        method, path, json=body, headers={"X-Workspace-Id": alice.workspace_id}
    )
    assert response.status_code == 404


async def test_members_of_another_workspace_are_hidden(alice, bob):
    base = f"/v1/workspaces/{alice.workspace_id}/members"
    assert (await bob.client.get(base)).status_code == 404
    added = await bob.client.post(base, json={"email": bob.email, "role": "owner"})
    assert added.status_code == 404


async def test_listing_shows_only_own_documents(alice, bob):
    await alice.upload()
    assert (await bob.client.get("/v1/documents")).json()["items"] == []


async def test_roles(alice, bob):
    base = f"/v1/workspaces/{alice.workspace_id}/members"
    added = await alice.client.post(base, json={"email": bob.email, "role": "viewer"})
    assert added.status_code == 200
    document_id = await alice.upload()
    scope = {"X-Workspace-Id": alice.workspace_id}

    assert (await bob.client.get("/v1/documents", headers=scope)).json()["items"]
    denied = await bob.client.delete(f"/v1/documents/{document_id}", headers=scope)
    assert denied.status_code == 403
    assert (await bob.client.get(base)).status_code == 200
    promote = await bob.client.post(base, json={"email": bob.email, "role": "owner"})
    assert promote.status_code == 403

    bob_id = added.json()["user_id"]
    assert (await alice.client.delete(f"{base}/{bob_id}")).status_code == 204
    assert (await bob.client.get("/v1/documents", headers=scope)).status_code == 404


async def test_last_owner_cannot_leave_or_demote_themselves(alice):
    base = f"/v1/workspaces/{alice.workspace_id}/members"
    alice_id = (await alice.client.get("/v1/auth/me")).json()["user"]["id"]
    assert (await alice.client.delete(f"{base}/{alice_id}")).status_code == 409
    demote = await alice.client.post(base, json={"email": alice.email, "role": "viewer"})
    assert demote.status_code == 409
