"""Cache behavior — no network."""

from nba_mcp import cache


def test_cached_computes_once_then_reuses(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "_CACHE_DIR", tmp_path)
    calls = {"n": 0}

    def producer():
        calls["n"] += 1
        return {"value": calls["n"]}

    first = cache.cached("t", {"a": 1}, ttl_seconds=60, producer=producer)
    second = cache.cached("t", {"a": 1}, ttl_seconds=60, producer=producer)

    assert first == second == {"value": 1}
    assert calls["n"] == 1


def test_cached_recomputes_after_ttl(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "_CACHE_DIR", tmp_path)
    calls = {"n": 0}

    def producer():
        calls["n"] += 1
        return calls["n"]

    assert cache.cached("t", {"a": 1}, ttl_seconds=0, producer=producer) == 1
    assert cache.cached("t", {"a": 1}, ttl_seconds=0, producer=producer) == 2


def test_different_params_are_isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "_CACHE_DIR", tmp_path)
    a = cache.cached("t", {"a": 1}, 60, lambda: "a")
    b = cache.cached("t", {"a": 2}, 60, lambda: "b")
    assert (a, b) == ("a", "b")
