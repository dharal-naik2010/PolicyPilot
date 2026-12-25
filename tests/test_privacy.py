"""Uploads must be private to the session that made them. No API calls: embeddings are faked."""

import json
import time

import pytest

from policypilot import vectorstore as vs

FIXTURE = "evals/fixtures/injected_policy.pdf"  # any small PDF with numbered clauses


@pytest.fixture
def collection(tmp_path, monkeypatch):
    monkeypatch.setattr(
        vs, "embed", lambda texts, task_type, use_cache=True: [[1.0, 0.0]] * len(texts)
    )
    return vs.get_collection(path=str(tmp_path / "chroma"))


def test_uploads_are_visible_only_to_their_session(collection):
    vs.index_pdf(FIXTURE, collection, source="ReAssure", owner=vs.PUBLIC)
    alice = vs.index_private_upload(
        FIXTURE, "my_policy.pdf", owner="session-alice", collection=collection
    )
    bob = vs.index_private_upload(
        FIXTURE, "my_policy.pdf", owner="session-bob", collection=collection
    )

    assert alice != bob  # same filename, separate unguessable sources: no overwrite
    assert vs.list_sources(collection=collection) == ["ReAssure"]  # anonymous: public only
    assert set(vs.list_sources("session-alice", collection)) == {"ReAssure", alice}
    assert set(vs.list_sources("session-bob", collection)) == {"ReAssure", bob}
    assert not vs.can_access(alice, "session-bob", collection)
    assert vs.can_access("ReAssure", "session-bob", collection)
    assert vs.source_label(alice) == "my_policy"


def test_expired_uploads_are_purged_but_public_policies_stay(collection, monkeypatch):
    vs.index_pdf(FIXTURE, collection, source="ReAssure", owner=vs.PUBLIC)
    old = vs.index_private_upload(FIXTURE, "old.pdf", owner="s1", collection=collection)

    real_time = time.time
    monkeypatch.setattr(vs.time, "time", lambda: real_time() + vs.PRIVATE_TTL_S + 60)
    fresh = vs.index_private_upload(FIXTURE, "fresh.pdf", owner="s1", collection=collection)

    assert vs.purge_expired_uploads(collection=collection) > 0
    remaining = vs.list_sources("s1", collection)
    assert old not in remaining
    assert fresh in remaining and "ReAssure" in remaining


def test_private_uploads_do_not_touch_the_committed_cache(tmp_path, monkeypatch):
    cache = tmp_path / "embeddings_cache.json"
    cache.write_text("{}")
    monkeypatch.setattr(vs, "EMBED_CACHE", str(cache))

    class FakeEmbedding:
        values = [0.5, 0.5]

    class FakeModels:
        def embed_content(self, model, contents, config):
            return type("R", (), {"embeddings": [FakeEmbedding()] * len(contents)})()

    monkeypatch.setattr(vs, "get_client", lambda: type("C", (), {"models": FakeModels()})())
    vs.embed(["private clause text"], "RETRIEVAL_DOCUMENT", use_cache=False)
    assert json.loads(cache.read_text()) == {}
    vs.embed(["public clause text"], "RETRIEVAL_DOCUMENT", use_cache=True)
    assert len(json.loads(cache.read_text())) == 1


def test_private_upload_requires_an_owner(collection):
    with pytest.raises(ValueError):
        vs.index_private_upload(FIXTURE, "x.pdf", owner=vs.PUBLIC, collection=collection)


def test_telemetry_never_logs_a_private_upload_name(tmp_path, monkeypatch):
    from policypilot import telemetry
    from policypilot.schemas import AgentResult, Usage

    monkeypatch.setattr(telemetry, "LOG_PATH", tmp_path / "q.jsonl")
    private = AgentResult(
        query="q",
        source="upload-1a2b3c4d5e6f7a8b-Alice_policy",
        decision=None,
        steps=[],
        usage=Usage(),
    )
    public = AgentResult(query="q", source="ReAssure", decision=None, steps=[], usage=Usage())
    assert telemetry.log_result(private)["source"] == "private upload"
    assert telemetry.log_result(public)["source"] == "ReAssure"
    assert "Alice" not in (tmp_path / "q.jsonl").read_text()
