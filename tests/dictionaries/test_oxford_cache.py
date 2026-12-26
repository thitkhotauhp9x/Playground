from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from app.libs.dictionaries.oxford_cache import OxfordPageCache, restore_snapshot


def _write_process_entries(arguments: tuple[str, int, int]) -> int:
    path, start, count = arguments
    cache = OxfordPageCache(path, busy_timeout_ms=10_000)
    return sum(
        cache.put(
            f"process-{index}", body=f"<html>{index}</html>", status_code=200,
            final_url=None, encoding="utf-8"
        )
        for index in range(start, start + count)
    )


def test_cache_round_trip_and_normalized_key(tmp_path: Path) -> None:
    cache = OxfordPageCache(tmp_path / "cache.db")
    assert cache.get("  Hello   WORLD ") is None
    assert cache.put(
        "hello world", body="<html>hello</html>", status_code=200,
        final_url="https://example.test/hello", encoding="utf-8"
    )
    entry = cache.get("HELLO WORLD")
    assert entry is not None
    assert entry.body == "<html>hello</html>"
    assert entry.status_code == 200
    assert cache.metrics.snapshot()["cache_hits"] == 1


def test_not_found_uses_shorter_ttl(tmp_path: Path) -> None:
    now = [100.0]
    cache = OxfordPageCache(
        tmp_path / "cache.db", success_ttl_seconds=100,
        not_found_ttl_seconds=5, clock=lambda: now[0]
    )
    assert cache.put(
        "missing", body="not found", status_code=404,
        final_url=None, encoding="utf-8"
    )
    assert cache.get("missing") is not None
    now[0] += 6
    assert cache.get("missing") is None


def test_transient_status_is_not_cached(tmp_path: Path) -> None:
    cache = OxfordPageCache(tmp_path / "cache.db")
    assert not cache.put(
        "temporary", body="unavailable", status_code=503,
        final_url=None, encoding="utf-8"
    )
    assert cache.get("temporary") is None


def test_disabled_cache_does_not_create_database(tmp_path: Path) -> None:
    path = tmp_path / "disabled.db"
    cache = OxfordPageCache(path, enabled=False)
    assert cache.get("hello") is None
    assert not cache.put(
        "hello", body="html", status_code=200, final_url=None, encoding="utf-8"
    )
    assert not path.exists()


def test_clear_removes_entries(tmp_path: Path) -> None:
    cache = OxfordPageCache(tmp_path / "cache.db")
    assert cache.put(
        "hello", body="html", status_code=200, final_url=None, encoding="utf-8"
    )
    assert cache.clear()
    assert cache.get("hello") is None


def test_concurrent_thread_writes(tmp_path: Path) -> None:
    cache = OxfordPageCache(tmp_path / "threads.db", busy_timeout_ms=10_000)

    def write(index: int) -> bool:
        return cache.put(
            f"word-{index}", body=f"<html>{index}</html>", status_code=200,
            final_url=None, encoding="utf-8"
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert all(executor.map(write, range(80)))
    assert all(cache.get(f"word-{index}") is not None for index in range(80))


def test_concurrent_process_writes(tmp_path: Path) -> None:
    path = str(tmp_path / "processes.db")
    jobs = [(path, start, 20) for start in (0, 20, 40, 60)]
    with ProcessPoolExecutor(max_workers=4) as executor:
        assert sum(executor.map(_write_process_entries, jobs)) == 80
    cache = OxfordPageCache(path)
    assert all(cache.get(f"process-{index}") is not None for index in range(80))


def test_corrupt_database_is_quarantined_and_recreated(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.db"
    path.write_text("not a sqlite database", encoding="utf-8")
    cache = OxfordPageCache(path)
    assert cache.get("hello") is None
    assert cache.put(
        "hello", body="recovered", status_code=200, final_url=None, encoding="utf-8"
    )
    assert cache.get("hello").body == "recovered"
    assert list(tmp_path.glob("corrupt.db.corrupt-*"))


def test_snapshot_can_be_restored(tmp_path: Path) -> None:
    source = OxfordPageCache(tmp_path / "source.db")
    snapshot = tmp_path / "snapshot.db"
    restored_path = tmp_path / "restored.db"
    assert source.put(
        "hello", body="<html>snapshot</html>", status_code=200,
        final_url=None, encoding="utf-8"
    )
    assert source.backup_to(snapshot)
    assert restore_snapshot(snapshot, restored_path)
    entry = OxfordPageCache(restored_path).get("hello")
    assert entry is not None
    assert entry.body == "<html>snapshot</html>"
