from genome_evolution.graph import EvidenceGraph
from genome_evolution.registry import RegistryStore


def test_evidence_graph_traverses_assertion_edges(tmp_path):
    s = RegistryStore(tmp_path)
    s.append(
        "assertions",
        {
            "record_id": "a1",
            "assertion_id": "a1",
            "subject_id": "g1",
            "object_id": "p1",
            "predicate": "correlated_with",
        },
    )
    g = EvidenceGraph(tmp_path)
    assert g.outgoing("g1")[0]["assertion_id"] == "a1"
    assert g.incoming("p1")[0]["assertion_id"] == "a1"


def test_evidence_graph_can_read_sqlite_backend(tmp_path):
    from genome_evolution.graph import EvidenceGraph
    from genome_evolution.registry.sqlite_store import SQLiteRegistryStore

    store = SQLiteRegistryStore(tmp_path / "registry.sqlite")
    store.append(
        "assertions",
        {
            "record_id": "a1",
            "subject_id": "gene:x",
            "predicate": "regulates",
            "object_id": "gene:y",
        },
    )
    assert EvidenceGraph(store).outgoing("gene:x")[0]["record_id"] == "a1"
