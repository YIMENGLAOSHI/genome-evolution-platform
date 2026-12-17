.PHONY: test validate catalog demo compile manifest clean

test:
	PYTHONPATH=src python -m pytest -q

validate:
	python scripts/validate_release.py
	python scripts/validate_catalogs.py

catalog:
	python scripts/validate_catalogs.py

demo:
	PYTHONPATH=src python scripts/build_synthetic_registry.py

compile:
	python -m compileall -q src scripts integration/ctdna_modeling

manifest:
	python scripts/make_file_manifest.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache
