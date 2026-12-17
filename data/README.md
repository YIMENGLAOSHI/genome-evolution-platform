# Data storage rules

`raw/` stores immutable source files and manifests; `normalized/` stores schema-versioned transformations; `registry/` stores append-only JSONL identity/event/assertion ledgers. Never check controlled human data into this repository. Examples ending in `.synthetic` are fabricated fixtures only.
