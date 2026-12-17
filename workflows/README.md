# Workflow execution and provenance

This directory contains optional workflow scaffolds. Installing Snakemake or an upstream tool is explicit; no data are downloaded and no third-party executable is run automatically.

For any installed upstream executable, use `scripts/run_tool.py` to capture the exact argv (no shell), software identifier/version, input SHA-256, stdout/stderr hashes, exit status, and runtime. Pin the upstream repository commit and separately review its license before redistribution. See `config/tool_profiles.yaml` for non-executable command templates; verify the CLI against the pinned software version before use.

The sample `Snakefile` only validates/normalizes small synthetic gene records. It is not a full genome-wide phylogenetic workflow.
