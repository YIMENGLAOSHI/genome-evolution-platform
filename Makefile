.PHONY: test schemas lint results results-check panel panel-check validate catalog check demo compile manifest manifest-check clean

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

schema-gate:
	python scripts/schema_gate.py --strict

# G4 账本门：追加式 / 状态迁移 / 独立性 / provenance（空账本记为 skip）
ledger-gate:
	python scripts/ledger_gate.py --strict

# G6 接口门：contract v1 五文件字段 / 指纹 / manifest
interface-gate:
	python scripts/export_contract_v1.py --check
	python scripts/interface_gate.py --strict

# G5 复算门：可复算相位 differences=0，不可复算相位必须写原因
recompute-gate:
	python scripts/recompute_gate.py --strict

# G7 数据与许可门：矩阵判定，default deny，controlled 拒收
policy-gate:
	python scripts/data_policy_gate.py --strict

# 兼容旧名：validate = 完整验收链（G1 + G4 + 文档单源 + lint/format + 测试 + 清单 + release 复算）
validate: schema-gate ledger-gate policy-gate recompute-gate interface-gate docs-check lint format-check test schemas results-check release-verify manifest-check

release-verify:
	@for f in results/phase*/release.json; do \
		python scripts/validate_release.py --release "$$(dirname $$f)" --verify-only || exit 1; \
	done
	python scripts/migrate_phase_dirs.py --verify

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

# 一条命令跑齐 CI：G1 + 文档 + lint/format + pytest + 清单 + release 复算
check: validate

demo:
	PYTHONPATH=src python scripts/build_synthetic_registry.py

compile:
	python -m compileall -q src scripts integration/ctdna_modeling

manifest:
	python scripts/make_file_manifest.py

manifest-check:
	python scripts/make_file_manifest.py --check

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache
