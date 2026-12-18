.PHONY: test schemas lint results results-check panel panel-check validate catalog check demo compile manifest clean

test:
	PYTHONPATH=src python -m pytest -q

lint:
	ruff check src tests scripts integration

format-check:
	ruff format --check src tests scripts integration

schemas:
	python scripts/validate_release.py
	python scripts/validate_catalogs.py
	python scripts/sync_doc_versions.py --check

docs-check:
	python scripts/sync_doc_versions.py --check

# 兼容旧名：validate = schemas
validate: schemas

results:
	python scripts/build_results_release.py

# 只校验 results/ 清单与磁盘一致（CI 用）
results-check:
	python scripts/build_results_release.py --check

# Phase 4 面板：需要网络（UniProt + OMA）；已有 compact 数据则自动复用
panel:
	python scripts/fetch_driver_panel.py

panel-check:
	python scripts/recompute_trackability.py --check

catalog:
	python scripts/validate_catalogs.py

# 一条命令跑齐 CI 三项：lint + format + pytest + schema
check: lint format-check test schemas results-check

demo:
	PYTHONPATH=src python scripts/build_synthetic_registry.py

compile:
	python -m compileall -q src scripts integration/ctdna_modeling

manifest:
	python scripts/make_file_manifest.py

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache
