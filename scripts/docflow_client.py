"""Minimal DocFlow API client for the scripts. Standard library only.

API_URL                  default http://localhost:8000
S3_UPLOAD_URL_OVERRIDE   replace the scheme and host of pre-signed URLs, for running
                         inside Compose where the object store is "s3", not "localhost"
"""

import hashlib
import http.cookiejar
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

API_URL = os.environ.get("API_URL", "http://localhost:8000")
S3_OVERRIDE = os.environ.get("S3_UPLOAD_URL_OVERRIDE")


class ApiError(Exception):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status


class Client:
    def __init__(self, base_url: str = API_URL) -> None:
        self.base_url = base_url
        self.token: str | None = None
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, method: str, path: str, body: object = None, **headers: str) -> Any:
        data = None if body is None else json.dumps(body).encode()
        if data:
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(  # noqa: S310
            self.base_url + path, data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(request, timeout=60) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            raise ApiError(error.code, error.read().decode(errors="replace")) from None
        return json.loads(raw) if raw else None

    def sign_in(self, email: str, password: str) -> None:
        """Log in, registering the account first if it does not exist."""
        credentials = {"email": email, "password": password}
        try:
            result = self.request("POST", "/v1/auth/login", credentials)
        except ApiError as error:
            if error.status != 401:
                raise
            result = self.request("POST", "/v1/auth/register", credentials)
        self.token = result["access_token"]

    def upload(self, filename: str, content: bytes, content_type: str) -> str:
        created = self.request(
            "POST",
            "/v1/uploads",
            {
                "filename": filename,
                "size_bytes": len(content),
                "content_type": content_type,
                "sha256": hashlib.sha256(content).hexdigest(),
            },
        )
        document_id: str = created["document"]["id"]
        if created["upload"]:
            send_file(created["upload"], content)
            self.request("POST", f"/v1/uploads/{document_id}/complete")
        return document_id

    def wait_until_done(self, ids: list[str], timeout: float = 600) -> dict[str, str]:
        """Poll until every document is READY or FAILED; return id -> status."""
        deadline = time.monotonic() + timeout
        done: dict[str, str] = {}
        while len(done) < len(ids):
            for document_id in ids:
                if document_id in done:
                    continue
                status = self.request("GET", f"/v1/documents/{document_id}")["status"]
                if status in ("READY", "FAILED"):
                    done[document_id] = status
            if len(done) < len(ids):
                if time.monotonic() > deadline:
                    raise TimeoutError(f"{len(ids) - len(done)} documents still processing")
                time.sleep(1)
        return done

    def search(self, query: str, mode: str = "hybrid", limit: int = 10) -> list[dict[str, Any]]:
        params = urllib.parse.urlencode({"q": query, "mode": mode, "limit": limit})
        hits: list[dict[str, Any]] = self.request("GET", f"/v1/search?{params}")["hits"]
        return hits


def send_file(target: dict[str, Any], content: bytes) -> None:
    """POST a file to a pre-signed URL as multipart/form-data."""
    url = target["url"]
    if S3_OVERRIDE:
        # The POST policy signature does not cover the host, so this is safe.
        override = urllib.parse.urlsplit(S3_OVERRIDE)
        url = (
            urllib.parse.urlsplit(url)
            ._replace(scheme=override.scheme, netloc=override.netloc)
            .geturl()
        )
    boundary = uuid.uuid4().hex
    body = bytearray()
    for name, value in target["fields"].items():
        body += (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        ).encode()
    body += (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="f"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    body += content + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(  # noqa: S310
        url,
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60):  # noqa: S310
        pass
