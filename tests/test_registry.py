import pytest

from genome_evolution.registry import RegistryStore


def test_append_is_idempotent_and_collision_checked(tmp_path):
    s = RegistryStore(tmp_path)
    r = {"record_id": "a", "value": 1}
    assert s.append("genes", r) is True
    assert s.append("genes", r) is False
    with pytest.raises(ValueError):
        s.append("genes", {"record_id": "a", "value": 2})
