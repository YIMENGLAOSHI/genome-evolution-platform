.PHONY: test schemas lint validate catalog check demo compile manifest clean

test:
	PYTHONPATH=src python -m pytest -q

lint:
	ruff check src tests scripts integration

schemas:
	python scripts/validate_release.py
	python scripts/validate_catalogs.py

# 兼容旧名：validate = schemas
validate: schemas

catalog:
	python scripts/validate_catalogs.py

# 一条命令跑齐 CI 三项：lint + pytest + schema
check: lint test schemas

demo:
	PYTHONPATH=src python scripts/build_synthetic_registry.py

compile:
	python -m compileall -q src scripts integration/ctdna_modeling

manifest:
	python scripts/make_file_manifest.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache
