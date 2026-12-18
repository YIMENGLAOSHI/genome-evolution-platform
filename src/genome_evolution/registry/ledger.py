"""Typed ledger operations over the append-only registry."""

from __future__ import annotations

from ..evidence import validate_provenance
from ..models.events import assess_event
from ..models.phenotype import validate_association
from .store import RegistryStore


class EventLedger:
    def __init__(self, store: RegistryStore):
        self.store = store

    def append(self, event: dict) -> dict:
        assessment = assess_event(event)
        if event.get("status") in {"supported", "validated"} and not assessment["valid"]:
            raise ValueError(
                "cannot append supported/validated event: " + "; ".join(assessment["problems"])
            )
        record = {**event, "record_id": event.get("event_id"), "assessment": assessment}
        self.store.append("events", record)
        return assessment


class EvidenceLedger:
    def __init__(self, store: RegistryStore):
        self.store = store

    def append_provenance(self, record: dict) -> None:
        validate_provenance(record)
        self.store.append("provenance", record)

    def append_phenotype_assertion(self, assertion: dict) -> None:
        problems = validate_association(assertion)
        if problems:
            raise ValueError("invalid phenotype assertion: " + "; ".join(problems))
        self.store.append("assertions", {**assertion, "record_id": assertion.get("assertion_id")})

    def append_interaction_assertion(self, assertion: dict) -> None:
        problems = validate_association(assertion)
        if problems:
            raise ValueError("invalid interaction assertion: " + "; ".join(problems))
        if assertion.get("predicate") not in {
            "physically_interacts_with",
            "genetically_interacts_with",
            "co_localizes_with",
            "regulates",
        }:
            raise ValueError("unsupported interaction predicate")
        self.store.append("interactions", {**assertion, "record_id": assertion.get("assertion_id")})
