# M1 Spec：契约冻结（D1–D5）

**版本**：v2 终版（P1–P8 已拍板，可直接执行）

**日期**：2026-12-18

**依据**：[架构设计](ARCHITECTURE_cross_species_evidence_infra.md) §0.2 / §3.5 / §4 / §5

**事实基线**：`genome-evolution-platform` @ `d02294b`（0.2.1）、`ctdna-modeling` @ `4497c2a`

**执行边界**：本文件只定义「改什么、怎么验、什么算通过」。本轮不写实现代码、不改仓库；可执行变更清单见 §7，交给开发工程师在独立分支执行。

---

## 0. 本 spec 覆盖的五件事

| 段 | 内容 | 对应缺陷 |
|---|---|---|
| §1 | 31 个 schema（30 既有 + 新增 `release.schema.json`）的 `$id` / version / owner / status，`$id` 方案与迁移步骤 | D1、D3 |
| §2 | `data/<date>_phaseN` → `results/<phase>/` 迁移（保留旧数据 + 兼容指针） | D6 |
| §3 | `SCHEMA_VERSIONS.json` ↔ 目录一致性、CI gate、`release.json` 字段 | D2、D3、D4、D5 |
| §4 | 两仓五级量表双轨映射、字段、示例、`verification_flags` 用法 | D9 |
| §5 | 验收清单（可机器判定） | 全部 |
| §6 | 决策记录（P1–P8 已关闭） | — |
| §7 | 给开发工程师的可执行变更清单（分支、逐文件、验收、回滚） | — |

**M1 的完成定义**：G0–G3 门全绿 + 6 个旧相位目录各有一条有效 release + 31/31 schema 有合规 `$id` + 双轨映射落到 `evidence_mapping.json` 并由测试覆盖 + `pytest ≥56 passed`（含新增测试，0 skipped）。**不包含**：benchmark、consumer 实际接入、事件证据重审（这些是 M3–M5）。

---

## 1. Schema 清单与 `$id` 方案

### 1.1 现状（已逐文件核实）

- 30 个 `.schema.json`，全部是 Draft 2020-12；`SCHEMA_VERSIONS.json` 只列了 **29** 个（缺 `protein_metadata_observation`）。
- M1 将新增第 31 个 `release.schema.json`（P7 已拍板），因此目标态是 **31 个 `.schema.json` + 1 个清单 = 32 个 schema 工件**。
- 只有 **7** 个带 `$id`，且分成**两种前缀**：
  - 6 个：`https://example.org/genome-evolution/schemas/<file>`
  - 1 个：`https://example.org/genome-evolution-platform/schemas/<file>`（`protein_metadata_observation`）
- 没有任何 schema 带 per-file `version` 字段；版本只存在于 `SCHEMA_VERSIONS.json`（而且无人读取）。
- **关键事实**：`grep` 全仓 `src/ scripts/ tests/ integration/` 无任何代码读取 `$id`，也无任何代码读取 `SCHEMA_VERSIONS.json`。因此本轮 `$id` 改造对运行时是零风险；同时也说明「清单」目前完全未被强制执行，这正是 D2 的根因。
- `schema_fingerprint()` 只哈希一个语义 spec 字典（`SCHEMA_VERSION` + SBS96 描述 + 技术上下文 + missingness + continuous），**不哈希 schema 文件字节**，所以改 `$id` 不会改变指纹，ctdna 侧 pin 不受影响。

### 1.2 `$id` 方案决策

| 方案 | 可解析 | 成本 | 风险 | 结论 |
|---|---|---|---|---|
| A. 保持 `example.org` | 否（保留域名，非本项目） | 0 | 高：已有两种前缀，属虚假权威标识 | 否决 |
| B. `urn:genome-evolution:schema:<name>:<ver>` | 否（`urn:` 不可解引用） | 低 | 中：外部工具/编辑器无法解引用，跨文件 `$ref` 只能靠本地注册表 | 否决（作为离线别名保留，见 1.4） |
| C. 自建域名 `https://schemas.<domain>/...` | 是 | 高（域名+证书+托管） | 中：需要长期运维承诺 | 暂不采用 |
| **D. GitHub Pages（推荐）** | **是** | **低**（仓库设置一次） | 低：仓库改名/转私有会失效，用 `schema_id_map.json` 兜底 | **采用** |

**采用方案 D**：`$id` = 仓库 Pages 上的稳定 URL，前缀冻结为

```
P = https://yimeng2026.github.io/genome-evolution-platform/schemas/
```

理由（按重要性排序）：

1. **可解析且零新增基础设施**：不需要买域名、配 DNS、发证书；开启 Pages 是一次性动作。
2. **与文件路径一一对应**：`$id = P + <basename>`，可机械校验（`$id` 与文件名不一致即失败），避免再次出现两种前缀。
3. **CI 不依赖网络**：校验用本地 `referencing.Registry` 构建 `$id → 文件` 映射，Pages 不可用不影响任何门禁；可解析性只在「对外引用」场景需要。
4. **不把版本写进 `$id`**：`$id` 标识「这个 schema 资源」，版本由 `SCHEMA_VERSIONS.json.schema_versions{}` 承载。这样 1.0.x 内改字段不动 `$id`，consumer 的 pin 只在 major 升级时变。major 升级时统一迁到 `P + "v2/" + <basename>`（届时一次性复制目录，不追溯改历史 release）。

**否决 `urn:` 的核心理由**：`urn:` 只解决「唯一标识」，不解决「拿到 schema」。JSON Schema 生态里 `$ref` 解析、编辑器补全、外部审计都按 URI 取文档；`urn:` 需要每个消费者自建映射表，把「用一次」的成本转嫁成「每家用一次」。

**否决保持 `example.org` 的核心理由**：`example.org` 是 IETF 保留文档域名，不归本项目所有；当前 7 个文件已经分裂成两种前缀，继续沿用它等于把错误固化成契约。

### 1.3 31 个 schema：`$id`（目标值，逐行）

```
https://yimeng2026.github.io/genome-evolution-platform/schemas/ancestral_gene_state.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/assembly.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/construct_provenance.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/copy_number_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/evidence_item.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/evolutionary_event.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/evolutionary_rate_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_expression_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_family.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_instance.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_metadata_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_regulatory_assertion.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/interaction_assertion.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/locus_symbol.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/organism_sample.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/orthology_assertion.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/pangenome_membership.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/phenotype_association.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/phenotype_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/phylogeny.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/protein.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/protein_domain_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/protein_metadata_observation.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/provenance.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/release.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/reticulation_edge.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/sequence_record.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/taxon.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/taxon_mapping_assertion.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/transcript.schema.json
https://yimeng2026.github.io/genome-evolution-platform/schemas/variant_observation.schema.json
```

### 1.4 逐 schema 属性表

**version 规则**：初始值取「所属 bundle 的当前版本」= `1.0.1`；例外是 `locus_symbol` = `2.0.0`（与 `locus_symbol_schema` 及 symbolizer 的 `locus-symbol-schema-v2.0.0` 对齐），以及新建的 `release.schema.json` = `1.0.0`（无历史，从零起版）。version 写入 `SCHEMA_VERSIONS.json.schema_versions{}`，**不写进 schema 文件**，以保持本轮 diff 最小（只加 `$id`）。

**status 判定规则**

| status | 判定 |
|---|---|
| `stable` | 有代码路径直接消费该 schema 语义（JSON Schema 校验 / Python 校验函数 / 对外接口导出），且被测试覆盖 |
| `declared` | 只有 schema 文件与文档，无任何代码路径与 fixture |
| `legacy` | 已被新语义取代、保留仅为历史兼容（本轮为空） |

**owner**：契约责任人（本 spec 由技术架构师签发）。`架构` = 技术架构师，`开发` = 开发工程师，`学术` = 学术研究员。

| # | 文件 | version | owner | status | 代码路径 |
|---:|---|---|---|---|---|
| 1 | `ancestral_gene_state.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 2 | `assembly.schema.json` | 1.0.1 | 架构 | stable | `scripts/validate_live_harvest.py` JSON Schema |
| 3 | `construct_provenance.schema.json` | 1.0.1 | 学术 | declared | 无（事件侧只查布尔字段） |
| 4 | `copy_number_observation.schema.json` | 1.0.1 | 开发 | declared | 无 |
| 5 | `evidence_item.schema.json` | 1.0.1 | 架构 | stable | `evidence.validate_evidence` + 接口投影 |
| 6 | `evolutionary_event.schema.json` | 1.0.1 | 学术 | stable | `models/events.py` |
| 7 | `evolutionary_rate_observation.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 8 | `gene_expression_observation.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 9 | `gene_family.schema.json` | 1.0.1 | 架构 | stable | `registry/identity.py` 结构校验 |
| 10 | `gene_instance.schema.json` | 1.0.1 | 架构 | stable | `ingestion/normalize.py` + CLI + 测试 JSON Schema |
| 11 | `gene_metadata_observation.schema.json` | 1.0.1 | 开发 | stable | `validate_live_harvest.py` JSON Schema |
| 12 | `gene_regulatory_assertion.schema.json` | 1.0.1 | 开发 | declared | 无（`ledger.py` 只校验 predicate，不校验该 schema） |
| 13 | `interaction_assertion.schema.json` | 1.0.1 | 开发 | stable | `models/phenotype.py` + `registry/ledger.py` |
| 14 | `locus_symbol.schema.json` | **2.0.0** | 架构 | stable | `symbolizer.py` 输出结构 + 接口导出 |
| 15 | `organism_sample.schema.json` | 1.0.1 | 架构 | declared | 无 |
| 16 | `orthology_assertion.schema.json` | 1.0.1 | 学术 | stable | `models/orthology.py` + `import_orthofinder.py` |
| 17 | `pangenome_membership.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 18 | `phenotype_association.schema.json` | 1.0.1 | 学术 | stable | `models/phenotype.py` + `ledger.py` |
| 19 | `phenotype_observation.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 20 | `phylogeny.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 21 | `protein.schema.json` | 1.0.1 | 架构 | declared | 无（protein metadata 另走 #23） |
| 22 | `protein_domain_observation.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 23 | `protein_metadata_observation.schema.json` | 1.0.1 | 开发 | stable | `validate_live_harvest.py` JSON Schema |
| 24 | `provenance.schema.json` | 1.0.1 | 架构 | stable | `evidence.validate_provenance` |
| 25 | `release.schema.json`（**新增**） | 1.0.0 | 架构 | stable | G6 发布门用它校验 `release.json` |
| 26 | `reticulation_edge.schema.json` | 1.0.1 | 学术 | declared | 无 |
| 27 | `sequence_record.schema.json` | 1.0.1 | 架构 | declared | 无 |
| 28 | `taxon.schema.json` | 1.0.1 | 架构 | stable | `validate_live_harvest.py` JSON Schema |
| 29 | `taxon_mapping_assertion.schema.json` | 1.0.1 | 学术 | stable | `ingestion/taxonomy_crosswalk.py` |
| 30 | `transcript.schema.json` | 1.0.1 | 架构 | declared | 无 |
| 31 | `variant_observation.schema.json` | 1.0.1 | 开发 | declared | 无 |

**汇总**：`stable` 15 / `declared` 16 / `legacy` 0；既有 7 个带 `$id` 的文件里 6 个是 `declared`（只有 `protein_metadata_observation` 是 `stable`）——说明「有没有 `$id`」与「有没有被真正使用」目前完全不相关，这是本轮要修的结构问题。

**status 的后续动作**（P6 已拍板：保留 + 标注，不删）：16 个 `declared` 在 M1 全部保留，并在 `SCHEMA_VERSIONS.json` 为每项加 `consumer_note` 字段说明「当前无消费方」；不得删除文件，也不得为了「有消费方」而临时造调用。接入代码路径放到 M3–M4，届时把 `consumer_note` 改为实际消费方。

### 1.5 `$id` 迁移步骤

| 步 | 动作 | 校验 | 回滚 |
|---|---|---|---|
| S1 | 为 30 个既有文件写入 `$id`（23 个新增 + 7 个改写），新建的 `release.schema.json` 从创建起即带 `$id` | `$id == P + basename` 对 31/31 成立 | 删除新增行 / 还原 7 行 |
| S2 | 新增 `schemas/schema_id_map.json`：`{"$id": "相对路径"}` 31 条 | 键集合 == `$id` 集合；值集合 == 文件名集合 | 删文件 |
| S3 | `SCHEMA_VERSIONS.json` 增 `schema_id_prefix`、`schema_versions{}`（31 条）、`consumer_note{}`；`records` 补 `protein_metadata_observation` 与 `release.schema.json` | §3 C1–C5 全过 | 还原该 JSON |
| S4 | 校验器改为本地注册表：`referencing.Registry` 由 `schema_id_map.json` 构建；**禁止联网取 schema** | 断网跑 G1 仍通过 | 回到按文件名加载 |
| S5 | **开通 GitHub Pages**（P1 已拍板）：仓库 Settings → Pages → Source 选 `main` 分支 `/docs` 或根目录的发布方式，确保 `schemas/` 可访问；逐条请求 31 个 URL | 31/31 返回 200，`content-type` 为文本类，响应体 sha256 == 仓库文件 sha256 | 关 Pages；S1–S4 不受影响，可先合 |
| S6 | 打 tag `schemas-v1.0.1`，`release.json.schema.digest` 指向该 tag 的 schema 目录摘要 | tag 指向 commit == 生成 digest 的 commit | 删 tag |

**不做的**：不改字段、不改 `required`、不改标题；不在 schema 里加自定义关键字（版本只放清单）。

**风险与缓解**

| 风险 | 缓解 |
|---|---|
| Pages 未开启/被组织策略禁用 | P1 已拍板：S5 是实施清单内的显式动作（Settings → Pages），并作为 A7 的验收前置；S1–S4 不受影响，可先合 |
| Pages 首次生效有延迟（分钟级） | A7 允许重试窗口；门禁本身不依赖网络（A8），延迟不阻塞合并 |
| 仓库改名导致 `$id` 404 | `schema_id_map.json` 保证 CI 与本地永远可解析；对外公告新前缀，旧 URL 由 Pages 重定向兜底 |
| 外部消费者已硬编码 `example.org` 前缀 | 全仓核查无此类消费方；若未来出现，在 `schema_id_map.json` 保留 7 条 legacy 别名（映射到新 `$id`），不写回文件 |

---

## 2. `data/<date>_phaseN` → `results/<phase>/` 迁移

### 2.1 旧目录清单（已核实）

| 旧路径 | 文件数 | 大小 | 目标 phase | release_id | 说明 |
|---|---:|---:|---|---|---|
| `data/p53_panel_2026-12-17` | 5 | 36K | `phase1_p53_panel` | `R-2026-12-17.1` | TP53 家族 metadata + provenance |
| `data/p53_panel_2026-12-17_phase2a` | 8 | 336K | `phase2a_oma_panel` | `R-2026-12-17.1` | OMA 直系同源 + 置信度分布 |
| `data/p53_panel_2026-12-17_phase2b` | 11 | 948K | `phase2b_multi_anchor` | `R-2026-12-17.1` | 多锚点 + orthogroup 一致性 |
| `data/assembly_quality_2026-12-17` | 10 | 80K | `phase2c_assembly_quality` | `R-2026-12-17.1` | 8 物种组装质量 |
| `data/ctdna_gene_panel_2026-12-17_phase3` | 27 | 11M | `phase3_ctdna_panel` | `R-2026-12-17.1` | 11 基因可追踪性 |
| `data/live_harvest_2026-12-17` | 10 | 88K | `live_harvest` | `R-2026-12-17.1` | 59 条元数据原始落盘 |
| `data/normalized_live_harvest_2026-12-17` | 5 | 56K | `live_harvest` | 同上 | 规范化产物 → `artifacts/normalized/` |
| `data/p53_panel_runs` | 9 | 40K | 归入 phase1 / phase2a | 同上 | 3 个 `run_manifest.json` + stdout/stderr |
| `data/registry_seed` | 2 | 88K | **不进 release** | — | SQLite 账本状态，属 `data/registry/` 迁移目标（M2） |
| `results/synthetic_demo` | 2 | 小 | **不迁移** | — | 被 `scripts/build_synthetic_registry.py` 默认路径引用 |

**release_id 约定（P3 已拍板）**：`R-<数据日>.<序号>`，日期用**数据日**（即目录名里的 `2026-12-17`），不用发布日。同日多次发布用序号递增区分（`.1`、`.2`）。发布时间写入 `release.json.published_at`，与 `release_id` 解耦：这样「同一批数据重发」不会产生两个看似不同的 release，也便于按数据批次做对账。

### 2.2 目标目录

```
results/
  LEGACY_MAP.json                     # 旧路径 -> canonical 的唯一映射
  INDEX.json                          # 所有 release 的状态表（active/superseded/retracted/legacy）
  phase3_ctdna_panel/
    R-2026-12-17.1/
      release.json
      run_manifest.json
      checksums.sha256
      artifacts/
        manifest.json
        <原目录全部文件，保持相对结构>
        legacy/harvest_manifest.json  # 原始 manifest 原样保留
        normalized/                   # 仅 live_harvest：来自 normalized_live_harvest_*
      runs/
        run_01_fetch_.../             # 仅 p53_panel_runs 归入的相位
      logs/
      exports/                        # live_harvest 与 phase3 产出 contract v1
  phase2c_assembly_quality/ ...
```

### 2.3 迁移七条规则

| # | 规则 | 原因 |
|---|---|---|
| M1 | **只复制，不移动、不删除**旧目录 | `tests/test_live_harvest.py` 硬编码 `data/live_harvest_2026-12-17` 与 `data/normalized_live_harvest_2026-12-17`；`scripts/import_live_harvest.py` 写入后者。移动会直接打断测试链 |
| M2 | 旧目录内**唯一允许的新增**是一个 `RELEASE_POINTER.json` | 「加兼容指针」的最小写入；不改任何既有文件字节 |
| M3 | canonical 是 `results/<phase>/<release_id>/`；legacy 降级为只读镜像 | 外部引用只指 canonical，避免双份真相 |
| M4 | 每个 release 必须能从旧目录**逐字节复算**（digest 相等） | 迁移不能「顺手改格式」；否则无法证明是同一批数据 |
| M5 | M1 阶段**不改** tests/scripts 的路径常量；切换在 M2 单独做并保留 fallback | 保证 M1 结束时 `pytest` 仍 56/56 |
| M6 | 迁移后重生成 `FILE_MANIFEST.json` / `SHA256SUMS.txt`；旧路径仍在，旧引用不破 | 交付清单需包含新目录 |
| M7 | 回滚 = 删新 release 目录 + 删 pointer；不触碰旧文件 | 迁移可逆 |

### 2.4 `RELEASE_POINTER.json` 规格

写入每个被迁移的旧目录（如 `data/p53_panel_2026-12-17/RELEASE_POINTER.json`）：

```json
{
  "pointer_version": "gep_release_pointer_v1",
  "legacy_path": "data/p53_panel_2026-12-17",
  "status": "legacy_mirror",
  "canonical": "results/phase1_p53_panel/R-2026-12-17.1",
  "release_id": "R-2026-12-17.1",
  "phase": "phase1_p53_panel",
  "created_utc": "2026-12-18T00:00:00Z",
  "legacy_digest": "sha256:...",
  "canonical_digest": "sha256:...",
  "content_match": true,
  "digest_recipe": "sha256 over sorted '<relpath>\\0<file-sha256>\\n', excluding RELEASE_POINTER.json",
  "read_only_after": "2026-12-18",
  "note": "此后新工作只写 canonical；本目录仅作历史镜像"
}
```

**pointer 覆盖范围**：6 个相位目录 + `normalized_live_harvest_2026-12-17` + `p53_panel_runs` = 8 个目录写入 pointer。`p53_panel_runs` 同时服务 phase1 与 phase2a，用 `canonical`（主）+ `canonical_also`（次）表达：

```json
{
  "pointer_version": "gep_release_pointer_v1",
  "legacy_path": "data/p53_panel_runs",
  "canonical": "results/phase1_p53_panel/R-2026-12-17.1/runs",
  "canonical_also": ["results/phase2a_oma_panel/R-2026-12-17.1/runs"],
  "release_id": "R-2026-12-17.1",
  "legacy_digest": "sha256:...",
  "canonical_digest": "sha256:...",
  "content_match": true
}
```

`data/registry_seed` 本轮**不建 pointer**：它是账本状态而非发布产物，canonical 目标是 M2 的 `data/registry/`，在 `results/LEGACY_MAP.json` 中以 `status: "not_a_release"` 登记，避免被误当作可引用 release。

`results/LEGACY_MAP.json`：

```json
{
  "map_version": "gep_legacy_map_v1",
  "entries": [
    {"legacy": "data/p53_panel_2026-12-17", "canonical": "results/phase1_p53_panel/R-2026-12-17.1",
     "release_id": "R-2026-12-17.1", "status": "legacy_mirror", "canonical_digest": "sha256:..."}
  ]
}
```

**digest 定义（唯一口径）**：对目录内所有文件（排除 `RELEASE_POINTER.json`）按相对路径字典序，逐个拼接 `<relpath>`、`\0`、该文件 sha256、`\n`，再整体 sha256。这样「文件重命名」也会被发现。

### 2.5 引用兼容清单

| 现有引用形态 | 是否受影响 | 处理 |
|---|---|---|
| 测试硬编码 `data/live_harvest_2026-12-17`、`data/normalized_live_harvest_2026-12-17` | 否（目录仍在） | M1 不动；M2 切换并保留 fallback |
| 脚本默认输出 `results/synthetic_demo` | 否 | 不迁移该目录 |
| 文档里的绝对路径链接（如 `file:///workspace/genome-evolution-platform/scripts/...`） | 否（路径未变） | M2 统一改相对链接（本轮不做） |
| `FILE_MANIFEST.json` / `SHA256SUMS.txt` | 是（会变） | 迁移后重生成，并在 release 说明记录新旧清单摘要 |
| `harvest_manifest.json` 内的绝对路径（如 `"cwd": "/workspace/genome-evolution-platform"`） | 否 | 原样保留在 `artifacts/legacy/`，并标 `path_redaction.applied=false`；**新** release 必须脱敏 |
| `data/registry_seed/*.sqlite` | 否 | 不迁 release；M2 迁到 `data/registry/` 并保留旧副本 |

---

## 3. 一致性与质量门

### 3.1 `SCHEMA_VERSIONS.json` 目标结构（1.1.0）

在现有键之上**只增不改**：

```json
{
  "genome_evolution_schema": "1.0.1",
  "locus_symbol_schema": "2.0.0",
  "json_schema_draft": "2020-12",
  "schema_id_prefix": "https://yimeng2026.github.io/genome-evolution-platform/schemas/",
  "schema_versions": {
    "ancestral_gene_state.schema.json": "1.0.1",
    "locus_symbol.schema.json": "2.0.0"
  },
  "records": ["<31 个文件名，含 release.schema.json>"],
  "consumer_note": {
    "pangenome_membership.schema.json": "无消费方（M1 保留并标注）"
  },
  "identity_rules": {"...": "保持不变"},
  "versioning_policy": "保持不变"
}
```

**兼容性**：新增键对旧消费者无影响；`records` 由 29 补到 31（`protein_metadata_observation` + 新建的 `release.schema.json`）。`schema_versions` 必须覆盖 `records` 全部条目（上面示例只列 2 条示意）。

### 3.2 一致性检查 C1–C9（G1 的执行内容）

| 编号 | 检查 | 失败码 |
|---|---|---|
| C1 | `records` 集合 == `schemas/*.schema.json` 文件名集合（**双向**） | `MANIFEST_MISSING` / `MANIFEST_EXTRA` |
| C2 | 31/31 文件有 `$id`，且 `$id == schema_id_prefix + basename` | `SCHEMA_ID_MISSING` / `SCHEMA_ID_MISMATCH` |
| C3 | `$id` 全局唯一，且 `schema_id_map.json` 与之一一对应 | `SCHEMA_ID_DUP` / `ID_MAP_DRIFT` |
| C4 | `schema_versions` 键集合 == `records`，值为合法 `MAJOR.MINOR.PATCH` | `VERSION_INVALID` |
| C5 | 每个 per-file version ≤ `genome_evolution_schema`（逐段比较）；`locus_symbol.schema.json` 的版本 == `locus_symbol_schema` | `VERSION_RANGE` |
| C6 | 31/31 通过 Draft 2020-12 `check_schema` | `META_INVALID` |
| C7 | `schema_digest`（对 `name + sha256` 排序聚合）可复算且与 release 记录一致 | `DIGEST_MISMATCH` |
| C8 | 文档声明的版本（`docs/00_SCHEMA_V1.md`、`README.md`）== `pyproject.version` + `SCHEMA_VERSIONS`，由脚本注入而非手写 | `DOC_VERSION_DRIFT` |
| C9 | 无 schema 引用外部 URL（`$ref` 只允许本地 `#/...` 或已登记 `$id`） | `REMOTE_REF` |

C9 的理由：一旦引入远程 `$ref`，CI 的离线性与可重放性同时失效。

### 3.3 CI 门规格（G0–G3 + 新增 G1b）

| 门 | 命令（目标形态） | 通过判据 | 当前状态 |
|---|---|---|---|
| G0 环境 | `pip install -e ".[test,validation]"` + `python -c "import jsonschema, referencing"` | 退出码 0 | 无 CI |
| G1 schema | `python scripts/schema_gate.py --strict --json` | `passed=true`，C1–C9 全过 | 无此脚本 |
| G1b 清单 | 同 G1（C1/C4/C5 合并进同一脚本，避免两套真相） | 同上 | 无 |
| G2 测试 | `PYTHONPATH=src python -m pytest -q --strict-markers` | `≥56 passed`，0 skipped，0 error | 56 defined / 53 collected（D4） |
| G3 静态 | `ruff check src tests scripts integration` + `ruff format --check src tests scripts integration` | 退出码 0（P8：允许首轮一次 `--fix` 清账，之后零告警） | 无 ruff（D5） |
| G4 账本 | `python scripts/ledger_gate.py --strict` | C1–C9 之外的状态机与证据门 | M3 |

**G2 的具体改动要求**

1. `tests/test_schema_validation.py` 删除模块级 `importorskip`；改为在 `tests/test_environment.py` 里显式断言 `jsonschema` 可导入（缺失即 fail，不 skip）。
2. 删除 `assert len(schemas) == 30`；改为「目录集合 == `SCHEMA_VERSIONS.records`」。
3. 新增 `tests/test_schema_ids.py`：C1–C5 的测试化版本，确保 `pytest` 与 `schema_gate.py` 不出现两套判定。
4. CI 断言 `pytest --collect-only -q | tail -1` 的收集数 ≥ 基线（基线文件 `tests/BASELINE_COUNT`，初始 `56`）。

**G3 的具体改动要求**

1. `pyproject.toml` 增 `[tool.ruff]`：`target-version = "py310"`、`line-length = 100`、`extend-exclude = ["archives", "data", "conversation_archive", "docs/delivery_2026-12-17"]`。
2. `[tool.ruff.lint] select = ["E","F","I","UP","B","SIM"]`；`ignore = []`（首轮允许一次 `--fix`，但规则集不得缩减）。
3. 首轮落地时记录 `ruff check` 的基线计数到 `validation/RUFF_BASELINE.md`，后续只允许下降。

### 3.4 `release.json` 中与 schema 相关的字段

```json
{
  "release_id": "R-2026-12-17.1",
  "phase": "phase3_ctdna_panel",
  "data_date": "2026-12-17",
  "published_at": "2026-12-18T00:00:00Z",
  "schema": {
    "bundle_version": "1.0.1",
    "locus_symbol_version": "2.0.0",
    "json_schema_draft": "2020-12",
    "id_prefix": "https://yimeng2026.github.io/genome-evolution-platform/schemas/",
    "digest": "sha256:...",
    "files": [
      {"name": "gene_instance.schema.json", "version": "1.0.1",
       "id": "https://.../gene_instance.schema.json", "sha256": "..."}
    ]
  },
  "gates": [
    {"gate_id": "G1_schema", "passed": true,
     "command": "python scripts/schema_gate.py --strict --json",
     "output_sha256": "..."}
  ],
  "compat": {
    "legacy_paths": ["data/ctdna_gene_panel_2026-12-17_phase3"],
    "legacy_digest": "sha256:...",
    "pointer": "RELEASE_POINTER.json"
  }
}
```

约束：

- `schema.digest` 与 `artifacts/manifest.json` 里的 `schema.bindings` 必须一致（同一 digest）。
- `gates[]` 必须包含 G1/G2/G3 三条且全为 `passed=true` 才允许 `status=active`。
- `schema.files[].sha256` 必须等于目录内文件 sha256；任一条不符即发布失败。
- 新增字段对旧 consumer 无影响；`release.json` 自身由 `release.schema.json` 校验（P7：该 schema 在 M1 新增，与其余 30 个一并进入 `records`）。

> 数量口径：M1 前是 30 个 `.schema.json` + 1 个清单；M1 后是 31 个 `.schema.json` + 1 个清单。为避免再次出现 D2 类漂移，**任何文档与代码都不写死数量**，一切以 C1 的双向集合比较为准。

---

## 4. 五级量表：双轨映射

### 4.1 两套量表的来源与差异

| | GEP（`evidence.py`） | ctdna（README / `evidence_ledger.csv`） |
|---|---|---|
| 枚举 | `source_reported` → `computed` → `independently_reproduced` → `experimentally_validated` → `externally_validated` | `generated` → `executed` → `machine_checked` → `numerically_reproduced` → `externally_validated` |
| 语义轴 | 「这条证据是谁说的、复算到什么程度」 | 「这个产物被跑到什么程度、机器检查到什么程度」 |
| 问题 | 没有「机器校验通过」这一档，导致 `machine_checked` 无处落 | 没有「provider 直接报告」这一档，导致 `source_reported` 无处落 |

**结论**：两者是**不同轴上的五档**，强行合并必然丢信息。方案：保持双轨，新增 4 个字段承载差异，`consumer_level_hint` 由函数导出、禁止手填。

### 4.2 新增字段（全部可选、全部向后兼容）

| 字段 | 类型 | 取值 | 谁写 | 作用 |
|---|---|---|---|---|
| `level` | string | 现有 5 级枚举（**不改**） | GEP | 证据等级主口径 |
| `provenance_origin` | string | `upstream_provider` / `local_run` | GEP | 区分「provider 说的」与「我们跑出来的」 |
| `verification_flags` | object | `{gate_passed, numerically_reproduced, externally_validated}` 三个布尔 | GEP | 承载 ctdna 的机器校验细分，**不改变** `level` |
| `consumer_level_hint` | string | ctdna 5 级枚举 | **派生**，只读 | 供 consumer 写自己的台账 |
| `flag_evidence_ref` | array | 证据/运行 ID | GEP | 每个为 `true` 的 flag 必须有出处 |
| `grade_cap` | string / null | 5 级枚举 | 接口层 | 本字段/本 release 允许声称的上限 |
| `evidence_status` | string | `candidate/supported/validated/rejected/uncertain` | GEP | 与 `level` **正交**：状态是「结论强度」，等级是「证据强度」 |

### 4.3 派生规则（唯一实现口径）

```
if externally_validated:                    -> externally_validated
elif numerically_reproduced:                -> numerically_reproduced
elif gate_passed:                           -> machine_checked
elif level == "computed" or origin == local_run: -> executed
else:                                       -> generated
```

**等级下界（level_floor）**——用于 G4 一致性检查，防止「flag 为真但等级更低」：

| flag | 要求的最小 `level` |
|---|---|
| `gate_passed=true` | `computed` |
| `numerically_reproduced=true` | `independently_reproduced` |
| `experimentally_validated=true`（不导出） | `experimentally_validated` |
| `externally_validated=true` | `externally_validated` |

不变量：
- `level >= max(level_floor(flags))`，否则 `LEVEL_BELOW_FLOOR`。
- `consumer_level_hint <= grade_cap`（若 `grade_cap` 存在），否则 `HINT_OVER_CAP`。
- 每个 `true` 的 flag 必须出现在 `flag_evidence_ref` 中，否则 `FLAG_UNBACKED`。
- `consumer_level_hint` 在写出后不可再被手改（schema 标 `readOnly`）。

### 4.4 双轨对照表（含逐档示例）

| ctdna 等级 | 判定条件 | GEP `level` | GEP flags | `provenance_origin` | 本仓真实示例 |
|---|---|---|---|---|---|
| `generated` | 流程产出、无任何校验、也无 provider 出处 | `source_reported` | 全 false | `local_run` | 早期脚本落盘但未入账的中间 JSON（如 `data/p53_panel_runs/*/stdout.txt` 未被解析时） |
| `executed` | 实际跑过、留了日志/退出码 | `computed` | 全 false | `local_run` | `toolrun:c649cf85…`（`fetch_p53_panel.py` 成功执行，21.96s，exit 0） |
| `machine_checked` | 程序化校验/聚合通过 | `computed` 或 `source_reported` | `gate_passed=true` | 任一 | 59 条 live harvest 记录通过 `validate_live_harvest.py` 的 JSON Schema 校验；`pytest` 契约测试通过 |
| `numerically_reproduced` | 独立复算得到同值 | `independently_reproduced` | `gate_passed=true` + `numerically_reproduced=true` | 任一 | OMA `P04637` 的 `response_sha256` 在 Phase 2a/2b/3 三次独立脚本中精确匹配；KRAS `oma_group=0` 可独立复查询 |
| `externally_validated` | 外部独立验证 | `externally_validated` | + `externally_validated=true` | 任一 | **当前无任何记录**；接口默认禁止导出 |

补充：`source_reported` 且 `origin=upstream_provider`（如 “OMA 声明 TP53 属于 group 1458663”）映射为 `machine_checked` 或 `executed`，取决于是不是我们亲自校验过响应——这正是为什么要 `origin` 与 `flags` 两个维度，而不是一个等级数字。

### 4.5 五条记录示例（可直接作为 fixture）

```json
{"evidence_id":"EV-OMA-TP53-GROUP","level":"computed","provenance_origin":"upstream_provider",
 "verification_flags":{"gate_passed":true,"numerically_reproduced":true,"externally_validated":false},
 "consumer_level_hint":"numerically_reproduced","flag_evidence_ref":["run:phase2a","run:phase2b","run:phase3"],
 "evidence_status":"supported","claim_scope":"provider_asserted_orthology","grade_cap":"computed",
 "statement":"OMA 对 P04637 返回 oma_group=1458663、HOG F0782425.2c.7a、157 orthologs/144 taxa",
 "not_valid_for":["functional_conservation","clinical_interpretation"]}
```

```json
{"evidence_id":"EV-OMA-KRAS-NOGROUP","level":"computed","provenance_origin":"upstream_provider",
 "verification_flags":{"gate_passed":true,"numerically_reproduced":true,"externally_validated":false},
 "consumer_level_hint":"numerically_reproduced","evidence_status":"supported",
 "statement":"OMA 对 P01116 (KRAS) 返回 oma_group=0、orthologs=0；不是缺数据，是 provider 无法构建直系同源组",
 "not_valid_for":["absence_of_gene","assembly_quality_claim"]}
```

```json
{"evidence_id":"EV-LIVE-HARVEST-59","level":"computed","provenance_origin":"local_run",
 "verification_flags":{"gate_passed":true,"numerically_reproduced":false,"externally_validated":false},
 "consumer_level_hint":"machine_checked","evidence_status":"supported",
 "statement":"59 条公开元数据（taxa 24 / assemblies 10 / UniProt 20 / NCBI Gene 5）通过 JSON Schema 校验并幂等导入 SQLite",
 "not_valid_for":["completeness_claim","biological_validation"]}
```

```json
{"prior_id":"PR-TRACKABILITY-11","prior_kind":"trackability","subject":{"panel":"ctdna_11_genes"},
 "value":{"trackable":9,"not_trackable":2,"not_trackable_genes":["KRAS","BRAF"]},
 "strength":{"value":"descriptive","scale":"count","method":"OMA precomputed orthology presence","source_release":"OMA 2027"},
 "grade":"computed","grade_cap":"computed","consumer_level_hint":"machine_checked",
 "not_valid_for":["assay_performance","diagnostic_use","functional_conservation"],
 "provenance_ref":"release:phase3_ctdna_panel/R-2026-12-17.1"}
```

```json
{"event_id":"EVT-HGT-CAND-001","level":"computed","provenance_origin":"local_run",
 "verification_flags":{"gate_passed":false,"numerically_reproduced":false,"externally_validated":false},
 "consumer_level_hint":"executed","evidence_status":"candidate",
 "statement":"某基因树/物种树冲突，但仅 1 个 independence_group，污染与取样未评估",
 "not_valid_for":["confirmed_hgt","clinical_interpretation"]}
```

### 4.6 `verification_flags` 使用纪律

| 允许 | 禁止 |
|---|---|
| 用 flag 表达「机器校验通过」而 `level` 仍留在 `computed` | 用 flag 把 `level` 隐式升级（`level` 必须显式改，且受 `level_floor` 约束） |
| 同一记录内多个 flag 同时为真（例如已复算又已外部验证） | 只写 flag 不给 `flag_evidence_ref` |
| consumer 用 `consumer_level_hint` 写自己的台账 | consumer 反向把 ctdna 的 `machine_checked` 写成 GEP 的 `independently_reproduced` |
| 对已发布记录**追加**一条新证据表达等级变化 | 覆写旧记录、或改写 consumer 已发布行 |

---

## 5. 验收清单

**前置**：`pip install -e ".[test,validation]"`（不装此 extra 的验收一律无效）。

### A. Schema 与 `$id`

| # | 验收项 | 命令 | 期望 |
|---|---|---|---|
| A1 | 31 个文件全部有 `$id` | `python scripts/schema_gate.py --strict --json` | `checks.C2=pass` |
| A2 | `$id` 与前缀 + 文件名一致 | 同上 | `checks.C2=pass`，0 个 mismatch |
| A3 | `$id` 唯一、映射表一一对应 | 同上 | `checks.C3=pass` |
| A4 | 旧 `example.org` 前缀 0 残留 | `grep -c "example.org" schemas/*.schema.json` | 0 |
| A5 | 31/31 通过 Draft 2020-12 | 同上 | `checks.C6=pass` |
| A6 | 无远程 `$ref` | 同上 | `checks.C9=pass` |
| A7 | Pages 31 条 URL 可解析 | 逐条 `curl -sI` | 31×200；响应体 sha256 == 本地文件 |
| A8 | 断网跑 G1 仍通过 | 断网 + 同命令 | 退出码 0 |

### B. 清单一致性

| # | 验收项 | 期望 |
|---|---|---|
| B1 | `records` 与目录双向相等 | `checks.C1=pass`，`missing=[]`、`extra=[]` |
| B2 | `schema_versions` 覆盖 31 条（含 `release.schema.json`） | `checks.C4=pass` |
| B3 | per-file version ≤ bundle version；`locus_symbol` == 2.0.0 | `checks.C5=pass` |
| B4 | 文档版本 == pyproject + SCHEMA_VERSIONS | `checks.C8=pass`；`grep "0.2.0" docs/00_SCHEMA_V1.md` 为 0 |
| B5 | 故意删一条 `records` → G1 失败 | `MANIFEST_MISSING`，退出码 1 |
| B6 | 故意改一个 `$id` → G1 失败 | `SCHEMA_ID_MISMATCH`，退出码 1 |

### C. 测试与静态检查

| # | 验收项 | 命令 | 期望 |
|---|---|---|---|
| C1 | 收集数不低于基线 | `pytest --collect-only -q \| tail -1` | ≥ 56（`tests/BASELINE_COUNT`） |
| C2 | 全绿且无 skip | `pytest -q` | `≥56 passed`，0 skipped |
| C3 | 不装 `jsonschema` 时**失败**而非 skip | 临时卸载后跑 | 退出码 ≠ 0，报 `test_jsonschema_installed` |
| C4 | ruff 通过 | `ruff check src tests scripts integration` | 退出码 0 |
| C5 | ruff 规则集未被缩减 | `ruff check --show-settings` | 含 `E,F,I,UP,B,SIM` |
| C6 | 无硬编码 schema 数量 | `grep -rn "== 30" tests scripts` | 0 命中 |

### D. 数据迁移

| # | 验收项 | 期望 |
|---|---|---|
| D1 | 6 个 phase 各有 `R-2026-12-17.1` 目录 | 6/6 存在且含 `release.json`/`run_manifest.json`/`checksums.sha256` |
| D2 | 旧目录字节未变 | 迁移前后 `legacy_digest` 相等 |
| D3 | pointer 与 canonical 对齐 | 8 个旧目录 `content_match=true`，`canonical_digest` 一致（`p53_panel_runs` 见 §2.4 的双目标写法；`registry_seed` 本轮不建 pointer） |
| D4 | `LEGACY_MAP.json` 覆盖全部旧路径 | 9 条（8 条 `legacy_mirror` + 1 条 `not_a_release`），无重复 `legacy` |
| D5 | 测试未被迁移打断 | `pytest -q` 仍 ≥56 passed |
| D6 | 演示脚本仍可跑 | `python scripts/build_synthetic_registry.py` 退出码 0 |
| D7 | 全仓清单已重生成 | `FILE_MANIFEST.json` 含 `results/` 新路径；`SHA256SUMS.txt` 行数 == 文件数 |

### E. 双轨证据

| # | 验收项 | 期望 |
|---|---|---|
| E1 | 4 个新字段写入映射与 schema | `integration/ctdna_modeling/evidence_mapping.json` 含 `level/provenance_origin/verification_flags/consumer_level_hint/grade_cap`；`evidence_item.schema.json` 含同名可选字段（M4 再嵌进 contract） |
| E2 | `consumer_level_hint` 为只读派生 | schema 标 `readOnly: true`；代码中无手写赋值点 |
| E3 | 派生函数 5 条分支全被测 | 5 个 fixture 各命中一条 |
| E4 | `level_floor` 生效 | 构造 `gate_passed=true` + `level=source_reported` → `LEVEL_BELOW_FLOOR` |
| E5 | `FLAG_UNBACKED` 生效 | 构造 flag 无 ref → 失败 |
| E6 | `externally_validated` 导出被拒 | 构造该等级导出 → `HINT_OVER_CAP`/禁止 |
| E7 | 5 条示例 fixture 可校验 | 逐条通过 schema + 一致性检查 |
| E8 | GEP 枚举未变 | `diff` `EVIDENCE_LEVELS` 与基线一致 |

### F. 发布

| # | 验收项 | 期望 |
|---|---|---|
| F1 | `release.json` 通过自身 schema | `release.schema.json` 已在 `records` 中且校验通过 |
| F2 | `schema.digest` 与 `artifacts/manifest.json` 一致 | 相等 |
| F3 | `gates[]` 含 G1/G2/G3 且全 true | 3/3 |
| F4 | 只读复算通过 | `python scripts/validate_release.py --release <dir> --verify-only` 退出码 0 |
| F5 | 旧 release 不被改写 | 发布后 `git status` 仅新增，无修改已发布文件 |

---

## 6. 决策记录（已关闭，无待拍板项）

| # | 决策 | 结果 | 落到哪 |
|---|---|---|---|
| P1 | `$id` 前缀 | **GitHub Pages**：`https://yimeng2026.github.io/genome-evolution-platform/schemas/`；开通 Pages 写进实施清单 | §1.2、§1.5 S5、§7 |
| P2 | per-file 版本初值 | 29×`1.0.1` + `locus_symbol` `2.0.0`；新建 `release.schema.json` 用 `1.0.0` | §1.4 |
| P3 | `release_id` 日期 | **数据日**：`R-2026-12-17.1`；发布时间写 `published_at` | §2.1、§2.2、§3.4 |
| P4 | 旧目录处置 | 保留到 M2，不删；`INDEX.json` 标 legacy | §2.3 M1/M7、§2.4 |
| P5 | M1 是否切 tests/scripts | 不切；M1 只做复制 + pointer | §2.3 M5、§2.5 |
| P6 | 16 个 `declared` | 保留 + `consumer_note` 标注，不删 | §1.4 |
| P7 | `release.schema.json` | M1 就加 | §1.4 #25、§3.4、F1 |
| P8 | ruff 首轮 | 允许一次 `--fix`，之后零告警 | §3.3 G3、§5 C4/C5 |

**决策带来的两处连带修正**：① 因为 P3 改为数据日，`release.json` 的 `source_date` 字段更名为 `data_date`，并新增 `published_at`；② 因为 P7 在 M1 加 `release.schema.json`，schema 总数与 `records` 从 30 变 31，验收项 A1/A5/A7/B2 已同步。

---

## 7. 给开发工程师的可执行变更清单

### 7.1 分支与提交

| 项 | 值 |
|---|---|
| 仓库 | `yimeng2026/genome-evolution-platform` |
| 基线 | `d02294b`（0.2.1） |
| 分支 | `chore/m1-contract-freeze` |
| PR 目标 | `main`（禁止直推；`main` 需 G0–G3 全绿） |
| PR 标题 | `M1: 契约冻结（$id / 清单一致性 / results 布局 / 证据双轨）` |
| 提交切分 | 6 个 commit，顺序见 7.2；每个 commit 独立可回滚 |

### 7.2 按文件的改动清单

**K1 — `$id` 与清单（对应 S1–S4、A/B 组）**

| 文件 | 改动 |
|---|---|
| `schemas/*.schema.json`（30 个既有） | 加/改 `$id` 为 `P + 文件名`：23 个新增该键、7 个改写（6 个 `example.org/genome-evolution` + 1 个 `example.org/genome-evolution-platform`）。**不动** `title`/`required`/`properties` |
| `schemas/release.schema.json` | 新建；`$id` 同样按前缀；定义 §3.4 的字段与必填集；`version` 走清单 `1.0.0` |
| `schemas/schema_id_map.json` | 新建；31 条 `$id → 相对路径`，按 `$id` 字典序 |
| `schemas/SCHEMA_VERSIONS.json` | 增 `schema_id_prefix`、`schema_versions{}`（31 条）、`consumer_note{}`（16 个 declared）；`records` 补 `protein_metadata_observation`、`release.schema.json`；`genome_evolution_schema` 保持 `1.0.1` |
| `scripts/schema_gate.py` | 新建；实现 C1–C9；`--strict`（警告即失败）、`--json`（机器可读）；退出码 0/1/2；**只用本地文件 + `referencing.Registry`，禁止网络** |
| `scripts/validate_release.py` | 改为：仓级校验委托 `schema_gate.py`；新增 `--release <dir>` 与 `--verify-only`（只读复算 checksums 与 digest，任一漂移即失败） |

**K2 — 测试与静态检查（对应 D4/D5、C 组）**

| 文件 | 改动 |
|---|---|
| `tests/test_schema_validation.py` | 删模块级 `pytest.importorskip("jsonschema")`；删 `assert len(schemas) == 30`，改为「目录集合 == `records`」 |
| `tests/test_environment.py` | 新建；显式断言 `jsonschema`、`referencing` 可导入（缺失即 fail，不 skip） |
| `tests/test_schema_ids.py` | 新建；C1–C5 的 pytest 镜像，调用 `schema_gate` 的同一函数，避免双份判定 |
| `tests/BASELINE_COUNT` | 新建；内容 `56`；CI 断言收集数 ≥ 该值 |
| `pyproject.toml` | 增 `[tool.ruff]`（`target-version="py310"`、`line-length=100`、`extend-exclude` 四目录）与 `[tool.ruff.lint]`（`select=["E","F","I","UP","B","SIM"]`）；`[project.optional-dependencies]` 增 `dev = ["ruff==<锁定版本>"]`；`pytest` 配置增 `--strict-markers` |
| `.github/workflows/ci.yml` | 新建；job 顺序 G0→G1→G2→G3；缓存 pip；不联网除 pip |
| `validation/RUFF_BASELINE.md` | 新建；记录首轮 `ruff check` 计数与 `--fix` 摘要 |

**K3 — 数据迁移（对应 §2、D 组）**

| 文件 | 改动 |
|---|---|
| `results/<phase>/R-2026-12-17.1/release.json`（6 个 phase） | 新建；按 §3.4 字段；`data_date=2026-12-17`、`published_at`=实际生成时刻 |
| `results/<phase>/R-2026-12-17.1/run_manifest.json` | 新建；由旧 `harvest_manifest.json` **字段映射**生成，缺字段记 `null` 并标 `reproducibility: limited`；**不编造**未记录的值 |
| `results/<phase>/R-2026-12-17.1/artifacts/` | 从旧目录逐字节复制，保持相对结构；原始 manifest 放 `artifacts/legacy/` |
| `results/<phase>/R-2026-12-17.1/artifacts/manifest.json` | 新建；文件清单 + 记录数 + schema 绑定 |
| `results/<phase>/R-2026-12-17.1/checksums.sha256` | 新建；覆盖目录内除自身外全部文件 |
| `results/INDEX.json` | 新建；6 条 release，初始 `status=active` |
| `results/LEGACY_MAP.json` | 新建；9 条（8 `legacy_mirror` + `registry_seed` 的 `not_a_release`） |
| `data/p53_panel_2026-12-17/RELEASE_POINTER.json` 等 8 处 | 新建 pointer；`legacy_digest`/`canonical_digest` 必须相等；`p53_panel_runs` 用 `canonical` + `canonical_also` |
| `scripts/migrate_phase_dirs.py` | 新建；只读旧目录、只写新目录与 pointer；带 `--dry-run` 与 `--verify`；默认拒绝覆盖已存在 release |
| `FILE_MANIFEST.json`、`SHA256SUMS.txt` | 用现有 `scripts/make_file_manifest.py` 重生成 |

**K4 — 证据双轨（对应 §4、E 组）**

| 文件 | 改动 |
|---|---|
| `schemas/evidence_item.schema.json` | 增 4 个**可选**字段：`provenance_origin`、`verification_flags`、`consumer_level_hint`（`readOnly`）、`grade_cap`；`level` 枚举**不变** |
| `src/genome_evolution/evidence.py` | 增 `derive_consumer_level()`（5 条分支）与 `level_floor()`；在 `validate_evidence` 中加 `LEVEL_BELOW_FLOOR`、`FLAG_UNBACKED`、`HINT_OVER_CAP` 校验；`EVIDENCE_LEVELS` 字面量**不改** |
| `integration/ctdna_modeling/evidence_mapping.json` | 新建；§4.4 对照表 + 派生规则 + 不变量，作为 M4 contract 的唯一来源 |
| `integration/ctdna_modeling/evidence_mapping.md` | 新建；给 consumer 的说明（含 5 条 fixture 与禁用清单） |
| `tests/test_evidence_mapping.py` | 新建；覆盖 5 条派生分支、3 个失败码、5 条 fixture、`EVIDENCE_LEVELS` 基线快照 |
| `tests/fixtures/evidence_mapping/*.json` | 新建；§4.5 的 5 条示例 |

**K5 — 文档版本单源（对应 D3、B4）**

| 文件 | 改动 |
|---|---|
| `docs/00_SCHEMA_V1.md` | 删除手写版本号，改为占位标记（如 `<!-- VERSION:auto -->`），由脚本注入 |
| `README.md` | 同上（「版本：0.2.1」改为标记） |
| `scripts/sync_doc_versions.py` | 新建；从 `pyproject.toml` + `SCHEMA_VERSIONS.json` 生成并回填；`--check` 模式用于 C8 |

**K6 — 发布收口（对应 F 组）**

| 文件 | 改动 |
|---|---|
| `results/<phase>/R-2026-12-17.1/*` | 补 `gates[]`（G1/G2/G3 的 command + output_sha256）与 `compat` 段 |
| `Makefile` | `validate` 目标改为串联 `schema_gate` + `pytest` + `ruff` + `sync_doc_versions --check`；新增 `release-verify` 目标 |
| `validation/VALIDATION_REPORT.md` | 更新数字与「测试只验证软件契约」声明 |

### 7.3 落地顺序与门禁

（K = 实施阶段；C = §5 的检查项编号，两者不要混用。）

| 阶段 | 内容 | 通过门 |
|---|---|---|
| K1 | `$id` + 清单 + gate 脚本 | G1 本地通过；A1–A6、B1–B6 |
| K2 | pytest/ruff/CI | G0–G3；§5 C1–C6 |
| K3 | 数据迁移 | D1–D7；`pytest` 仍 ≥56 passed |
| K4 | 证据双轨 | E1–E8 |
| K5 | 文档单源 | B4 |
| K6 | 发布收口 | F1–F5 |

**禁止事项**：不移动/删除旧目录；不改已发布 release 的任何文件；不改 `EVIDENCE_LEVELS`；不缩 ruff 规则集；不让 CI 联网取 schema；不在 `records` 缺项时用「跳过」代替失败。

### 7.4 验收命令（逐条可复制）

```bash
# 环境
pip install -e ".[test,validation,dev]"
python -c "import jsonschema, referencing; print('deps ok')"

# G1 schema + 清单（C1–C9）
python scripts/schema_gate.py --strict --json | tee /tmp/g1.json
python -c "import json;d=json.load(open('/tmp/g1.json'));assert d['passed'],d"

# G2 测试（期望 ≥56 passed, 0 skipped）
PYTHONPATH=src python -m pytest -q --strict-markers

# G3 静态
ruff check src tests scripts integration
ruff format --check src tests scripts integration

# 文档版本单源
python scripts/sync_doc_versions.py --check

# 迁移（先 dry-run，再落盘，再只读复算）
python scripts/migrate_phase_dirs.py --dry-run
python scripts/migrate_phase_dirs.py --write
python scripts/validate_release.py --release results/phase3_ctdna_panel/R-2026-12-17.1 --verify-only

# 迁移不改旧数据（应无输出）
git diff --name-only -- data | grep -v RELEASE_POINTER.json || true

# Pages 可解析（31 条，任一非 200 即失败）
curl -s -o /dev/null -w "%{http_code}\n" \
  https://yimeng2026.github.io/genome-evolution-platform/schemas/gene_instance.schema.json
```

### 7.5 回滚方式

| 范围 | 回滚操作 | 影响面 |
|---|---|---|
| 单个 commit | `git revert <sha>`（不用 `reset --hard`，保留审计） | 局部 |
| C1 `$id` | revert 该 commit；无代码读取 `$id`，运行时零影响；`schema_fingerprint` 不变 | 仅校验门 |
| C2 测试/CI | revert；恢复 `importorskip` 会回到「静默跳过」旧行为（不推荐长期停留） | 仅质量门 |
| C3 迁移 | 删 `results/<phase>/R-2026-12-17.1/`、`results/INDEX.json`、`results/LEGACY_MAP.json`、8 个 `RELEASE_POINTER.json`；旧目录从未被改，天然复原 | 只影响新目录 |
| C4 双轨 | 删除新增可选字段与 `derive_consumer_level`；因字段可选，旧记录不需迁移 | 仅新字段 |
| C5 文档 | revert；恢复手写版本号 | 仅文档 |
| 整体 | 关闭 PR，删除分支；仓库回到 `d02294b` | 全部 |

**回滚后必须复验**：`pytest -q` 仍 ≥56 passed；`scripts/build_synthetic_registry.py` 退出码 0；`git status` 干净。

---

## 附：M1 执行顺序（依赖图）

```
P1–P8 已拍板（§6）
   │
   ├─ K1 $id + 清单 + schema_gate ── A1–A6 / B1–B6
   │        └─ Pages 开通（S5）→ A7；断网复跑 → A8
   │
   ├─ K2 测试/ruff/CI ── §5 C1–C6
   ├─ K3 数据迁移（复制 + pointer + INDEX）── D1–D7
   ├─ K4 证据双轨（字段 + 派生 + fixture）── E1–E8
   ├─ K5 文档单源 ── B4
   └─ K6 发布收口（gates + compat + verify-only）── F1–F5
```
