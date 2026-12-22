import uuid

import pytest
from docflow_contracts.embedding import EMBEDDING_DIM, HashEmbedder

from app.config import Settings
from app.errors import Problem
from app.ratelimit import RateLimiter
from app.security.tokens import create_access_token, decode_access_token
from app.services.search import START, STOP, build_query, split_snippet

SECRET = "unit-test-secret-long-enough-for-hs256!!"


def test_access_token_round_trip_expiry_and_wrong_key():
    user = uuid.uuid4()
    assert decode_access_token(create_access_token(user, SECRET, 5), SECRET) == user
    assert decode_access_token(create_access_token(user, SECRET, -1), SECRET) is None
    assert decode_access_token(create_access_token(user, SECRET, 5), SECRET[::-1]) is None


def test_rate_limiter_refills():
    limiter = RateLimiter()
    for _ in range(3):
        limiter.check("k", 3, now=0)
    with pytest.raises(Problem) as error:
        limiter.check("k", 3, now=0)
    assert error.value.status == 429
    limiter.check("k", 3, now=25)  # one token every 20 s
    limiter.check("other", 3, now=0)


def test_split_snippet():
    parts = split_snippet(f"the {START}annual{STOP} leave {START}policy{STOP}")
    assert [(p.text, p.match) for p in parts] == [
        ("the ", False),
        ("annual", True),
        (" leave ", False),
        ("policy", True),
    ]


def test_single_mode_queries_only_scan_what_they_need():
    assert "<=>" not in build_query("keyword")
    assert "ts_rank_cd" not in build_query("semantic")
    assert "ts_rank_cd" in build_query("hybrid") and "<=>" in build_query("hybrid")


def test_hash_embeddings_are_unit_length_even_for_empty_text():
    for vector in HashEmbedder().embed(["hello world", ""]):
        assert len(vector) == EMBEDDING_DIM
        assert sum(v * v for v in vector) == pytest.approx(1.0)


def test_dev_secret_is_refused_outside_local(monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(environment="production", _env_file=None)
