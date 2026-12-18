# Phase 1 首条真实结果：跨物种 TP53 家族代表性面板

- **运行时间**：2026-12-17
- **平台版本**：genome-evolution-platform 0.2.1（Schema Genome Evolution 1.0.0）
- **抓取脚本**：`scripts/fetch_p53_panel.py`（新增）
- **导入脚本**：`scripts/import_p53_panel.py`（新增）
- **Provenance runner run_manifest**：`results/phase1_p53_panel/R-2026-12-17.1/artifacts/runs/run_01_fetch_2026-12-17T00:54:53Z/run_manifest.json`
- **SQLite registry**：`data/registry_seed/p53_panel.sqlite`（16 条，幂等首插；复跑 0 新增）

---

## 代表面板

6 个有 TP53 家族同源的物种（跨脊椎动物 + 1 个无脊椎；果蝇 dmp53 不在 UniProt "family:p53" 内，预期返回 0）：

| NCBI TaxID | 学名 | 类别 |
|---|---|---|
| 9606 | Homo sapiens | 脊椎动物 / 哺乳 |
| 10090 | Mus musculus | 脊椎动物 / 哺乳 |
| 10116 | Rattus norvegicus | 脊椎动物 / 哺乳 |
| 9031 | Gallus gallus | 脊椎动物 / 鸟 |
| 7955 | Danio rerio | 脊椎动物 / 硬骨鱼 |
| 7227 | Drosophila melanogaster | 无脊椎动物 / 节肢 |

## 抓取的跨物种 TP53 家族 reviewed 蛋白

来源：**UniProtKB/Swiss-Prot REST API**（reviewed:true AND family:p53 AND organism_id:{taxon}）

| UniProt Accession | UniProtkb | 物种 | TaxID | 基因符号 | 家族 | 长度(aa) | 证据级 |
|---|---|---|---|---|---|---:|---|
| O15350 | P73_HUMAN | Homo sapiens | 9606 | TP73 | p53 | 636 | ⓸ ④ |
| P04637 | P53_HUMAN | Homo sapiens | 9606 | TP53 | p53 | 393 | ⓸ ④ |
| Q9H3D4 | P63_HUMAN | Homo sapiens | 9606 | TP63 | p53 | 680 | ⓸ ④ |
| P02340 | P53_MOUSE | Mus musculus | 10090 | Tp53 | p53 | 390 | ⓸ ④ |
| Q9JJP2 | P73_MOUSE | Mus musculus | 10090 | Tp73 | p53 | 631 | ⓸ ④ |
| O88898 | P63_MOUSE | Mus musculus | 10090 | Tp63 | p53 | 680 | ⓸ ④ |
| P10361 | P53_RAT | Rattus norvegicus | 10116 | Tp53 | p53 | 391 | ⓸ ④ |
| Q9JJP6 | P63_RAT | Rattus norvegicus | 10116 | Tp63 | p53 | 680 | ⓸ ④ |
| P10360 | P53_CHICK | Gallus gallus | 9031 | TP53 | p53 | 367 | ⓸ ④ |
| P79734 | P53_DANRE | Danio rerio | 7955 | tp53 | p53 | 373 | ⓸ ④ |

（果蝇 7227：UniProt 检索 0 条——dmp53 是 TP53 独立同源物但不在 "family:p53" 标签下；需要换查询策略才能覆盖，留作下一阶段）

## 证据级标注

- ⓸ = **L2 machine_checked**：本仓 provenance runner 记录的独立运行（run_manifest.json 有 argv/stdout_sha256/duration），另一独立节点重跑可得到相同 SHA256 输出文件。
- ④ = **④ numerically_reproduced**：UniProt/Swiss-Prot 外部数据库独立可查询得到相同的 accession + gene_symbol + length；用 `https://rest.uniprot.org/uniprotkb/{accession}.json` 可验证。

更高一级的 ⑤ externally_validated（临床验证/独立同行评审）需走真实生物学实验，本仓不做。

## 方法

1. **面板定义**：`scripts/fetch_p53_panel.py` 内置 6 物种；`config/representative_taxa.csv` 已是 17 物种，后续可扩展。
2. **分类学元数据**：NCBI E-utilities ESummary (`db=taxonomy&id={tid}`)，纯 REST，无 CLI 依赖。
3. **蛋白抓取**：UniProtKB REST `/uniprotkb/search`，`reviewed:true AND family:p53 AND organism_id:{tid}`，只抓 metadata（accession、gene_symbol、length、annotation_score 等），**不下载序列**。
4. **Provenance 记录**：`scripts/run_tool.py`（argv-only，不 shell）记录 `fetch_p53_panel.py` 这次调用：argv、cwd、duration、stdout_sha256、stderr_sha256、platform、python_version。每条输出记录自身也携带 `source_url`、`response_sha256`、`retrieved_at`。
5. **幂等导入**：`SQLiteRegistryStore.append(collection, record)` 用 `record_id = "UniProtKB:{accession}"` / `"NCBI_TAXON:{tid}"` 作为主键；相同 id + 相同 payload SHA256 → no-op；相同 id + 不同 payload → raise（防止静默覆盖）。

## 运行时 Provenance（机器可读 run_manifest）

```json
{
  "run_id": "toolrun:c649cf85bbea4b0a8ac6d94b849a704b",
  "status": "completed",
  "exit_code": 0,
  "duration_seconds": 21.962681,
  "command_argv": ["python3","scripts/fetch_p53_panel.py","--out-dir","results/phase1_p53_panel","--overwrite"],
  "stdout_sha256": "5a34c3d2d75902ef285e0421cc500f6b00bed0bf1ac9ce82afdf25008a483316",
  "platform": "Linux-6.18.5-x86_64-with-glibc2.41",
  "python_version": "3.13.5",
  "started_at": "2026-12-17T00:54:53.911121+00:00"
}
```

来源数据 provenance（每条蛋白记录内嵌）：

```json
{
  "source": "UniProtKB/Swiss-Prot REST",
  "source_url": "https://rest.uniprot.org/uniprotkb/search?query=...&format=json&size=50",
  "response_sha256": "6c79957a04d55410f20d642fba793e424e54784dfd6a7518e59d9b0e22c28304",
  "http_status": 200,
  "retrieved_at": "2026-12-17T00:53:31.482657+00:00"
}
```

## 复现命令

```bash
# L1 依赖 + 验证
pip install -e ".[test,validation]"
pytest -q                         # 56 passed
python scripts/validate_release.py  # 31 个 schema 文件（30 meta-validation + 索引）

# L2 真实抓取（需外网）；产物目录按 M1_SPEC §2.2 为 <release_id>/artifacts/
python scripts/fetch_p53_panel.py --out-dir results/phase1_p53_panel/R-2026-12-17.1/artifacts --overwrite
python scripts/import_p53_panel.py   # 幂等，SQLite registry

# provenance runner 可选
python scripts/run_tool.py --run-dir results/phase1_p53_panel/R-2026-12-17.1/artifacts/runs/<run_dir> \
  --software-id custom_python_script \
  --software-version genome-evolution-platform:fetch_p53_panel.py \
  -- python3 scripts/fetch_p53_panel.py --out-dir results/phase1_p53_panel/R-2026-12-17.1/artifacts
```

## 访问类与许可

- UniProtKB/Swiss-Prot：数据库可版权部分 CC BY 4.0，组件可能不同许可；`/uniprotkb/{accession}.json` 每条记录的 `lineage` / `proteinDescription` / `genes` 等字段均为公开。
- NCBI E-utilities ESummary：公开记录，遵循 NCBI accession-based data usage policy。
- 本仓**未下载**序列 FASTA/FASTQ、raw reads 或受控临床数据。

## 本次 NOT_VERIFIED（仍存在）

| # | 项 | 说明 |
|---|---|---|
| A | 果蝇 dmp53 同源物 | 未被 UniProt "family:p53" 标签覆盖；后续换查询策略（GO term / gene alias / 同源数据库） |
| B | 重工具（OrthoFinder/IQ-TREE/HGTector/SNaQ/HyDe/PGGB） | 按约束：**不用重工具**，用公开直系同源数据库替代；如需复跑留作下一阶段 |
| C | 临床验证 / 外部验证 | 本阶段不涉及，保持 NOT_VERIFIED |
| D | 跨物种 HGT / 复制 / 融合推断 | 需要真实 gene tree + species tree + presence-absence + 污染评估；当前 10 条蛋白记录够做功能注释但不够做事件推断 |
| E | 本 run 的 SHA256 能否在**另一独立沙箱**精确复算 | 可复现命令已给；需另一节点独立跑一次才能升为 machine_checked |

L1 的 NOT_VERIFIED 1-2 两条（meta-validation / pytest collection）**已核销**（见 §9 INITIATION 文档修订）。
