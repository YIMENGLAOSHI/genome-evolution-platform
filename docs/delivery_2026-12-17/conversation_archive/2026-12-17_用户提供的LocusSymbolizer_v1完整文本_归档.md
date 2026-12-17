# 用户提供的 Locus Symbolizer v1 与跨物种扩展原文（内容归档）

> 本文是当前任务中用户消息的研究内容归档，保留其概念、字段和主要代码。它不将用户提出的假设认定为事实；工程修订意见另见平台 `docs/03_SYMBOLIZER_V2.md`、`docs/10_SYMBOLIZER_V2_DECISIONS.md`。

## 原始研究主张

**非常有意义，而且在 ctDNA 建模中几乎是必经之路——但前提是按“统计充分性（充分统计量）与误差等价类”来符号化，而不是试图无损压缩全基因组序列。**

人类基因组有约 3×10^9 个碱基，而单次 ctDNA 检测（尤其 MRD 或低负荷早筛）通常只在几十到数千个位点上观测极低频信号（VAF 10^-4–10^-2）。如果为每个坐标 j 单独设参数，模型维度会过大、难以识别；如果把全基因组当成均值池，又会丢失测序背景噪声、核小体保护和克隆拷贝数差异。

符号化、代码化的本质，是在“全基因组高维异质性”与“低维可识别动力学模型”之间建立确定性降维映射（Locus Symbolizer）。

### 建议符号化的维度

1. **测序与背景噪声等价类（Error-Context Symbol）**：参考 SBS96、GC、Repeat、Mappability；通过层级先验 partial pooling 共享背景误差分布。
2. **表观与片段组学状态（Chromatin & Fragmentomic State）**：考虑染色质可及性、核小体保护、片段长度和甲基化上下文。
3. **克隆与进化角色（Clonal & Driver Algebra）**：主干、亚克隆、driver/passenger、CHIP 背景风险；用 WBC 联合信息约束 CHIP 来源。

### 必须避免的陷阱

- 不要把 CN_T 和 multiplicity 等连续/整数物理量硬离散化。
- 符号粒度不能过细，避免组合类别稀疏退化。
- 符号规则应预注册、版本化，并用 LOO-CV、SBC 和预测性能检验。

## Locus Symbol Schema v1.0 的原始字段约定

- `err_sym = <mut_class>::<gc_bin>::<repeat_ctx>::<map_bin>`
- `bio_sym = <clonality>::<driver_role>::<chip_tier>::<chrom_state>`
- `loc_id`：对 `build|chrom|pos|ref|alt` 做 SHA-256 截断指纹。
- `tumor_cn` 与 `multiplicity` 保留数值输入。
- 输入包括 build、chrom、pos、ref、alt、前后碱基、GC、repeat、mappability、clonality、driver、CHIP tier、chromatin state、tumor CN、multiplicity。

## 用户给出的 Python 原型（整理版）

```python
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from typing import Optional

SCHEMA_VERSION = "locus_symbol_schema_v1.0"
_COMPLEMENT = {"A": "T", "T": "A", "C": "G", "G": "C"}


def normalize_mut_class(ref: str, alt: str,
                        prev_base: Optional[str] = None,
                        next_base: Optional[str] = None) -> str:
    r = ref.strip().upper()
    a = alt.strip().upper()
    if len(r) != 1 or len(a) != 1:
        return "INDEL"
    if r not in _COMPLEMENT or a not in _COMPLEMENT or r == a:
        return "OTHER"
    if r in ("A", "G"):
        pyr_ref = _COMPLEMENT[r]
        pyr_alt = _COMPLEMENT[a]
        three_prime = _COMPLEMENT.get(prev_base.strip().upper(), "") if prev_base else ""
    else:
        pyr_ref = r
        pyr_alt = a
        three_prime = next_base.strip().upper() if next_base else ""
    if pyr_ref == "C" and pyr_alt == "T":
        return "C>T_CpG" if three_prime == "G" else "C>T_nonCpG"
    return f"{pyr_ref}>{pyr_alt}"


def classify_gc_bin(gc_content: Optional[float]) -> str:
    if gc_content is None:
        return "unk_gc"
    if gc_content < 0.35:
        return "low_gc"
    if gc_content <= 0.55:
        return "mid_gc"
    return "high_gc"


@dataclass(frozen=True)
class LocusInput:
    build: str
    chrom: str
    pos: int
    ref: str
    alt: str
    prev_base: Optional[str] = None
    next_base: Optional[str] = None
    gc_content: Optional[float] = None
    is_repeat: bool = False
    is_low_mappability: bool = False
    clonality: str = "unk_clone"
    driver_role: str = "passenger"
    chip_tier: str = "low_chip"
    chrom_state: str = "unk_chrom"
    tumor_cn: float = 2.0
    multiplicity: float = 1.0


@dataclass(frozen=True)
class SymbolizedLocus:
    loc_id: str
    build: str
    err_sym: str
    bio_sym: str
    tumor_cn: float
    multiplicity: float
    schema_version: str = SCHEMA_VERSION


def symbolize_locus(locus: LocusInput) -> SymbolizedLocus:
    canonical_coord = f"{locus.build}|{locus.chrom}|{locus.pos}|{locus.ref.upper()}|{locus.alt.upper()}"
    loc_id = hashlib.sha256(canonical_coord.encode("utf-8")).hexdigest()[:12]
    mut_cls = normalize_mut_class(locus.ref, locus.alt,
                                  locus.prev_base, locus.next_base)
    gc_bin = classify_gc_bin(locus.gc_content)
    rep_ctx = "repeat" if locus.is_repeat else "non_rep"
    map_bin = "low_map" if locus.is_low_mappability else "high_map"
    err_sym = f"{mut_cls}::{gc_bin}::{rep_ctx}::{map_bin}"
    bio_sym = (f"{locus.clonality}::{locus.driver_role}::"
               f"{locus.chip_tier}::{locus.chrom_state}")
    return SymbolizedLocus(
        loc_id=loc_id, build=locus.build, err_sym=err_sym, bio_sym=bio_sym,
        tumor_cn=locus.tumor_cn, multiplicity=locus.multiplicity)


def get_schema_fingerprint() -> str:
    spec = {
        "version": SCHEMA_VERSION,
        "mut_classes": ["C>A", "C>G", "C>T_CpG", "C>T_nonCpG",
                        "T>A", "T>C", "T>G", "INDEL", "OTHER"],
        "gc_bins": ["low_gc", "mid_gc", "high_gc", "unk_gc"],
        "repeat_ctx": ["repeat", "non_rep"],
        "map_bins": ["low_map", "high_map"],
    }
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode("utf-8")).hexdigest()[:16]
```

## 用户给出的 Stan 对接主意

用户要求在 SEQC2 对照表中，按 `(platform, err_sym)` 聚合背景噪声先验，输出 `alpha_tech`、`beta_tech` 和 `schema_fingerprint`；未观测 symbol 回退到 platform-global prior。Stan 按 `err_sym_id[j]` 索引共享误差参数，而 `tumor_cn` 与 `multiplicity` 保留为精确数值。示意结构：

```stan
data {
  int<lower=1> K_err;
  array[J] int<lower=1, upper=K_err> err_sym_id;
  array[K_err] real<lower=0> alpha_tech;
  array[K_err] real<lower=0> beta_tech;
  array[J] real<lower=0> tumor_cn;
  array[J] real<lower=0> multiplicity;
}
parameters {
  array[K_err] real<lower=0, upper=0.05> eps_tech;
}
model {
  for (k in 1:K_err)
    eps_tech[k] ~ beta(alpha_tech[k], beta_tech[k]);
  for (j in 1:J) {
    real noise_j = eps_tech[err_sym_id[j]];
    // tumor CN 和 multiplicity 进入连续/精确 VAF 方程
  }
}
```

## 后续扩大研究目标的用户原话要点

用户明确表示：

> 继续发展，我要的不止是人类基因，我要兼容所有物种基因，并标注出所有基因的演化，甚至是单细胞生物之间的基因融合杂交，人工的基因工程，基因表型之间的相互作用。

并给出仓库链接：<https://github.com/yimeng2026/ctdna-modeling>，要求评价这个仓库并给出前沿指导。

随后用户明确要求“都要做”，并在最后再次要求“都做完，最后把所有文件都打包压缩发给我，包括对话内容”。
