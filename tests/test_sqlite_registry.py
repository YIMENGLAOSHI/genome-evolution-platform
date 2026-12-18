import pytest

from genome_evolution.registry import SQLiteRegistryStore


def test_sqlite_store_idempotent_and_conflict_safe(tmp_path):
    s = SQLiteRegistryStore(tmp_path / "registry.sqlite")
    assert s.append("genes", {"record_id": "g1", "value": 1}) is True
    assert s.append("genes", {"record_id": "g1", "value": 1}) is False
    with pytest.raises(ValueError):
        s.append("genes", {"record_id": "g1", "value": 2})
    assert s.read("genes")[0]["value"] == 1
