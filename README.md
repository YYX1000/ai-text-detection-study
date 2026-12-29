# ai-text-detection-study

**开源文本 AI 检测与「去 AI 味」规避对照实验**
*Open-source AI-text detectors, evasion experiments, and a teaching-oriented de-AI-flavor tool — with a multi-signal adjudication workflow.*

🔗 **仓库地址**：<https://github.com/YYX1000/ai-text-detection-study>

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Detectors](https://img.shields.io/badge/detectors-8%20really%20run-brightgreen.svg)](#实验结果摘要)
[![Samples](https://img.shields.io/badge/HC3%20samples-920%20(460%20pairs)-informational.svg)](data/build_log.md)
[![Gate status](https://img.shields.io/badge/gates-G0--G7%20closed-success.svg)](PROGRESS.md)

[中文](#ai-text-detection-study) · [English summary](#english-summary)

> ⚠️ **核心结论 / Key message**
> 检测结果只能作为启动进一步核查的线索，**不能直接认定作弊**。
> Any detector score is only a weak signal that justifies further evidence gathering — never, by itself, proof of misconduct.
> 依据见 [`report/flaw_analysis.md`](report/flaw_analysis.md) 与 [`report/ethics_report.md`](report/ethics_report.md)。

---

## 这个仓库是什么

一个**可复现的对照实验 + 教学工具包**：

- **对照实验**：在 920 条 HC3 中英译英配对样本（人类 vs ChatGPT-3.5，5 文体）上，真实运行 **8 个 AI 文本检测器**（统计类 / 分类器 / 零样本曲率 / 代理模型），测量基础性能、误报、以及 **Unicode 结构性规避**与**水印混排攻击**的削弱效果；
- **调研与对照**：10 个开源检测器/水印方案原理对比表、14+ 篇核实的文献数值对照、所有无法在本机环境复现的项目以**替代方案登记**（`report/substitutions.md`），不冒充实测；
- **教学与研判**：面向学生的「去 AI 味」写作教学 CLI（强制输出 AI 使用声明）与面向教师的五级证据链研判流程；
- **工程纪律**：门禁制开发（S0–S7 / G0–G7），阈值只用校准集，逐条出分、失败显式记录，合成数据与真实结果严格隔离。

> **目录**：[亮点](#亮点--key-findings) · [结果摘要](#实验结果摘要) · [图表](#图表预览) · [仓库结构](#仓库结构) · [快速开始](#快速开始--quick-start) · [门禁](#门禁与进度--gates) · [局限](#局限与边界--limitations) · [数据许可](#数据与许可--data--licenses) · [引用](#引用--citation) · [English](#english-summary)

---

## 亮点 / Key findings

| # | 发现 | 证据 |
| --- | --- | --- |
| 1 | **8 个检测器真实跑完全量**（744 测试 + 176 校准 + 1116 规避 AI × 8 = 15 888 行真实分数，0 失败）：HC3 分类器域内近乎完美（AUROC **0.9999**），自实现 Fast-DetectGPT（GPT-2 对）0.9935、TPR 92.7% | `data/results_basic.csv`、`data/results_evaded.csv` |
| 2 | **结构性扰动对统计类检测器是降维打击**：2%/5%/10% 同形字使困惑度基线 AUROC 0.992 → 0.861 / 0.530 / **0.038**；分类器更抗打但 10% 时阈值下 TPR 归零，fast_detect_gpt 仅存 6.2% | `report/flaw_analysis.md` §1.3 |
| 3 | **小校准集下阈值极不稳定**：仅追加 5 对 open_qa 样本，RADAR 的校准阈值就从 0.9950 跳到 0.9988，测试 TPR 从 20.1% 跌到 **1.3%**——高 AUROC ≠ 高 TPR | `report/flaw_analysis.md` §1.1 |
| 4 | **误报是系统性的**：8 个检测器在 372 条人类文本上越阈 **22 条**（26 次），73% 集中在 wiki_qa/medicine_qa/finance_qa，另有 4 条 open_qa 短回答；统计/曲率类误报部分同源 | `data/false_positive_cases.csv` |
| 5 | **水印混排比改写更致命**：Kirchenbauer 水印在 50% 混排下 TPR 90%，25% 混排即跌到 **5%**；人类误报 0/20 | `data/watermark_decay.csv` |
| 6 | **零样本曲率检测器必须绑定生成源模型**：自实现 DetectGPT-lite 对 GPT-2 生成文本方向正确（d 2.73–4.71 > 人类 2.17），但用 GPT-2 给 ChatGPT 文本打分时方向完全反向 | `report/flaw_analysis.md` §1.5 |
| 7 | **文献误引修正**：交叉核实发现 arXiv:2412.05139 评测的 7 个检测器不含 OpenAI RoBERTa，已更正多处引用；新增 2 条已核实文献进 `references.bib`（16 条） | `references.bib`、`survey/02_classifier_detectors.md` |

---

## 实验结果摘要

### 基础检测（HC3：ChatGPT-3.5 vs 人类，744 条测试集 = 372 人类 + 372 AI）

阈值来自 176 条校准集（`data/thresholds.json`）；`TPR@FPR=1%` 指**校准阈值下**的召回（校准人类 88 条，"严格大于人类最高分"，测试集 FPR 可能 >1%）。完整数据：`data/results_basic.csv`（5952 行 = 744×8）、`data/metrics.csv`（88 行，含文体/模型/长度切片）。

| 检测器 | 类别 | 实现 / 权重 | AUROC | TPR@校准阈值 | F1 | 测试集误报（FPR） |
| --- | --- | --- | --- | --- | --- | --- |
| **hc3** | 分类器 | `Hello-SimpleAI/chatgpt-detector-roberta` | **0.9999** | **100.0%** | 0.988 | 9/372（2.4%） |
| **gltr_lite** | 统计 | GPT-2 top-10/top-100 占比 + 平均对数概率 + LR（校准集拟合） | 0.9940 | 84.4% | 0.913 | 2/372（0.5%） |
| **fast_detect_gpt** | 零样本曲率 | 按论文自实现（arXiv:2310.05130 解析解，GPT-2 采样=打分） | 0.9935 | 92.7% | 0.960 | 2/372（0.5%） |
| **ppl_baseline** | 统计 | GPT-2 平均对数概率 | 0.9924 | 78.5% | 0.874 | 4/372（1.1%） |
| **mage** | 分类器 | `yaful/MAGE`（Longformer） | 0.9897 | 84.7% | 0.912 | 4/372（1.1%） |
| **openai** | 分类器 | `openai-community/roberta-base-openai-detector` | 0.9807 | 64.8% | 0.785 | 1/372（0.3%） |
| **radar** | 分类器 | `TrustSafeAI/RADAR-Vicuna-7B` | 0.8652 | 1.3% | 0.026 | 3/372（0.8%） |
| **binoculars_lite** | 代理（非官方） | gpt2/distilgpt2 交叉困惑度比取负——**不可代表官方 Binoculars** | 0.6003 | 0.8% | 0.016 | 1/372（0.3%） |

**切片发现**：短文本偏弱——`short(<700)` vs `long(>1000)` 的 TPR：openai 36.7% vs 73.3%、ppl_baseline 51.0% vs 85.8%、gltr_lite 63.3% vs 87.5%、fast_detect_gpt 79.6% vs 97.2%；open_qa（104 条）上 openai TPR 46.2% 为全部文体最低。

### Unicode 结构性规避（1116 条规避 AI 文本 × 8 检测器 = 8928 行）

2% / 5% / 10% 同形字（heavy 混入零宽字符）替换后的 **AUROC**（基线 → light → medium → heavy）；括号内为各强度下校准阈值 TPR：

| 检测器 | 基线 | light (2%) | medium (5%) | heavy (10%) |
| --- | --- | --- | --- | --- |
| fast_detect_gpt | 0.9935 | 0.942（50.5%） | 0.879（30.6%） | **0.731**（6.2%） |
| hc3 | 0.9999 | 0.995（95.7%） | 0.974（81.2%） | 0.523（0%） |
| mage | 0.9897 | 0.954（46.5%） | 0.836（5.1%） | 0.443（0%） |
| radar | 0.8652 | 0.777（0.3%） | 0.638（0%） | 0.279（0%） |
| gltr_lite | 0.9940 | **0.476**（0.8%） | 0.344（0%） | 0.131（0%） |
| openai | 0.9807 | **0.432**（0.3%） | 0.499（0%） | 0.465（0%） |
| ppl_baseline | 0.9924 | 0.861（2.2%） | 0.530（0%） | **0.038**（0%） |
| binoculars_lite（代理，不可解读） | 0.6003 | 0.851 | 0.936 | 0.610 |

> 防御成本极低：零宽字符可被正则检出，同形字可被 Unicode 规范化恢复——「易被绕过，但也可低成本防御」。

### 其他结果

| 实验 | 结果 | 数据 / 图 |
| --- | --- | --- |
| 真实误报 | 8 个检测器在 372 条人类文本中越阈 22 条（26 次）：wiki_qa 11、medicine_qa 4、open_qa 4、eli5 2、finance 1；3 条被 ≥2 个检测器同标 | `data/false_positive_cases.csv` |
| 水印生成 + 混排攻击（20 条 GPT-2 真实生成 × 1600 次试验） | 原文/75%/50%/25% 水印占比 TPR：100% / 100% / 90% / **5%**；人类误报 0/20 | `data/watermark_decay.csv` |
| 文献对照（未实测的检测器与改写攻击） | Fast-DetectGPT 黑盒 0.9338；DIPPER 使 DetectGPT 70.3%→4.6%；对抗改写使 RADAR / Fast-DetectGPT 的 TPR@1%FPR 降 64.49% / 98.96% 等 | `data/literature_benchmarks.md` |

### 图表预览

| ROC 曲线 | 规避削弱热力图 | 水印衰减曲线 |
| --- | --- | --- |
| ![ROC](figures/out/fig_roc.png) | ![heatmap](figures/out/fig_heatmap.png) | ![watermark](figures/out/fig_watermark_decay.png) |

📄 **Word 论文报告**：[`report/ai-text-detection-study.docx`](report/ai-text-detection-study.docx)（《面向教育场景的开源 AI 文本检测器实证评估与规避对照研究》：摘要、引言、相关工作、实验脚本、对照测试数据、对比图表、风险与伦理分析、参考文献）。仓库另附自动汇总脚本 `tools/build_report_docx.py`（默认输出 `report/ai-text-detection-study_report.docx`，数据更新后可一键重新生成）。

全部 6 张真实图表（`figures/out/fig_*.png`）均由独立脚本生成：`fig_roc.py`、`fig_scores.py`、`fig_metrics.py`、`fig_heatmap.py`、`fig_evade_bar.py`、`fig_watermark_decay.py`；`data/demo/` 下另有 6 张合成数据图用于管线自测。

---

## 仓库结构

```
├── README.md / GATES.md / PROGRESS.md       # 说明 / 各阶段门禁 / 进度与证据登记
├── run_all.sh                                # 离线自测链（无需 torch）
├── survey/                                   # 调研：10 个检测器/水印方案原理对比、冒烟指引、资源结论
├── data/
│   ├── samples.jsonl / calibration.jsonl     # HC3 配对样本库 920 条（测试 744 / 校准 176）
│   ├── results_basic.csv / results_calibration.csv / results_evaded.csv
│   ├── metrics.csv / thresholds.json         # 评测切片、校准阈值与 gltr_lite 权重
│   ├── false_positive_cases.csv              # 22 条越阈人类文本（逐条分数 + 归因）
│   ├── watermark_*.{jsonl,csv}               # 水印生成与混排实验
│   ├── literature_benchmarks.md / SOURCES.md / build_log.md
│   └── demo/                                 # 合成数据（明确标注 demo）
├── src/
│   ├── run_detector.py                       # 统一检测接口（8 个全量检测器适配器 + detectgpt_lite 冒烟）
│   ├── build_samples.py / calibrate.py / evaluate.py
│   ├── evaders/                              # 6 种规避手段（unicode 离线可跑；4 种 API 改写待 OPENAI_*）
│   └── watermark/                            # Kirchenbauer 水印生成、检测、混排攻击
├── figures/                                  # 6 个图表脚本 + 输出（真实 + demo）
├── tools/
│   ├── download_models.py                    # 权重下载与 SHA-256 校验（清单 models_manifest.json）
│   ├── build_report_docx.py                  # 生成 Word 实验报告（从仓库数据自动汇总）
│   └── deai_tool/                            # 「去 AI 味」写作教学 CLI（内置 AI 使用声明）
└── report/                                   # 缺陷归因 / 教师端研判流程 / 伦理报告 / 替代方案登记 / Word 实验报告（.docx）
```

---

## 快速开始 / Quick start

### 1. 环境与离线自测链（无需 torch，约 10 秒）

```bash
python3 -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt                        # 完整实验依赖（torch / transformers 等）
./run_all.sh                                           # ① 自测链：schema 校验、水印统计、unicode 扰动、demo 管线
```

### 2. 本地权重（不随仓库分发，约 4 GB）

```bash
python3 tools/download_models.py --verify              # 校验本地 models/ 全部文件 SHA-256
python3 tools/download_models.py                       # 按 tools/models_manifest.json 下载缺失模型
# ModelScope 直连 / hf-mirror 分块并行；下载后强制校验 SHA-256（曾出现并行下载静默损坏）
```

运行检测器前用环境变量指定本地权重路径（Windows PowerShell 用 `$env:NAME="..."`）：

```bash
export OPENAI_DETECTOR_PATH=models/roberta-base-openai-detector
export HC3_DETECTOR_PATH=models/chatgpt-detector-roberta
export RADAR_DETECTOR_PATH=models/RADAR-Vicuna-7B
export MAGE_DETECTOR_PATH=models/MAGE
export GPT2_PATH=models/gpt2 GPT2_PERFORMER_PATH=models/distilgpt2 DETECTGPT_PERTURB_MODEL=models/t5-small
```

### 3. 真实实验命令（CPU 可跑）

```bash
# ② 基础检测：校准集打分 → 校准阈值 → 测试集打分 → 评测
DETS=openai,hc3,radar,mage,ppl_baseline,gltr_lite,fast_detect_gpt,binoculars_lite
python3 src/run_detector.py --detectors $DETS --calibration data/calibration.jsonl \
    --input data/calibration.jsonl --output data/results_calibration.csv
python3 src/calibrate.py --results data/results_calibration.csv        # 阈值只来自校准集
python3 src/run_detector.py --detectors $DETS --calibration data/calibration.jsonl \
    --input data/samples.jsonl --output data/results_basic.csv
python3 src/evaluate.py --results data/results_basic.csv

# ③ 规避与水印（unicode 离线可跑；改写类手段需 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME）
python3 src/evaders/run_evaders.py --evaders unicode --input data/samples.jsonl --output data/evaded_pairs.jsonl
python3 src/run_detector.py --detectors $DETS --input data/evaded_pairs.jsonl --text-field new_text \
    --carry evader,strength --output data/results_evaded.csv
python3 src/watermark/generate_samples.py --model models/gpt2 --n 20 --start-index 0
python3 src/watermark/mix_attack.py --samples data/watermark_samples.jsonl --humans data/calibration.jsonl

# ④ 图表与教学工具
for f in figures/fig_*.py; do python3 "$f"; done
python3 tools/deai_tool/deai.py --demo        # 有 torch 时输出统计痕迹；无依赖自动降级为词法分析
python3 tools/deai_tool/deai.py --demo-human
```

> 单检测器耗时参考（18 核 CPU、无 GPU）：openai 0.60 s/条、hc3 0.52 s/条、radar 1.33 s/条、mage 1.36 s/条、fast_detect_gpt 0.63 s/条、binoculars_lite 0.54 s/条；详见 `survey/notes.md` 冒烟表。

---

## 门禁与进度 / Gates

阶段门禁定义见 [`GATES.md`](GATES.md)，逐项证据与替代方案见 [`PROGRESS.md`](PROGRESS.md) 与 [`report/substitutions.md`](report/substitutions.md)。

| 阶段 | 门禁 | 状态 | 核心证据 |
| --- | --- | --- | --- |
| S0 调研准备 | G0 | 通过（2 项替代） | `survey/detector_comparison.md`、`survey/notes.md`（9/10 本机实测；SynthID / 官方 Binoculars 以 S-01/S-02 替代） |
| S1 样本库构建 | G1 | 通过 | 920 条配对库；`data/build_log.md`；`build_samples.py --validate` PASS |
| S2 基础检测实验 | G2 | 通过 | `data/results_basic.csv` 5952 行、`metrics.csv` 88 行、ROC/分数/指标图 |
| S3 规避对照实验 | G3 | 有条件通过 | unicode × 8 矩阵 8928 行 + 水印混排曲线；API 改写等以 S-05~S-07 替代（见 `PROGRESS.md` 登记） |
| S4 缺陷归因分析 | G4 | 通过 | `report/flaw_analysis.md`、`data/false_positive_cases.csv`（22 条） |
| S5 工具与研判流程 | G5 | 通过 | `tools/deai_tool/`、`report/judgment_workflow.md` |
| S6 风险伦理报告 | G6 | 通过 | `report/ethics_report.md` |
| S7 开源仓库交付 | G7 | 通过 | 本仓库（MIT + CC-BY-SA 数据声明、自测链、权重清单、替代登记） |

---

## 局限与边界 / Limitations

- **文本时代**：真实实验文本为 **ChatGPT-3.5 时代**（HC3），AUROC 0.87–0.9999 的性能**不可外推**至 GPT-4 及更新模型（hc3 的 0.9999 是域内同分布结果）；
- **样本扩充**：920 条中 open_qa 为补足 G1-1 每文体 ≥50 对，用 `--augment-openqa` 放宽长度下限 300 字符追加 44 对——其人类回答普遍短于 ChatGPT 回答，造成部分误报与长度偏科（已在 `report/flaw_analysis.md` §0 记录）；
- **校准样本量**：校准集仅 88 条人类；阈值为"严格大于校准集人类最高分"（校准 FPR=0），测试 FPR 会略高于名义 1%，且 TPR@FPR=1% 对校准样本高度敏感（radar 阈值跳变即为例证）；
- **未实测项（替代登记）**：官方 Fast-DetectGPT 原实现、官方 DetectGPT（仅自实现 lite 版冒烟，GPT-2 打分对 ChatGPT 文本黑盒失配方向反向）、SynthID-Text（PyPI 包依赖 `jax[cuda]`，Windows CPU 无法安装）、官方 Binoculars（Falcon-7B 对，需 GPU）、4 种 API 改写手段、多模型切片与人工写的人类对照文本——均以文献数值或代理模型替代并逐条标注出处，详见 `report/substitutions.md`；
- **`binoculars_lite` 是失败的代理**：gpt2/distilgpt2 对的分数方向分文体不一致（AUROC 0.60），不能代表官方 Binoculars；
- **工程环境**：Windows 控制台需 `PYTHONIOENCODING=utf-8`（`run_all.sh` 已设置）；无 GPU；同时运行 ≥3 个重检测器进程在小内存机器上可能被系统终止。

---

## 数据与许可 / Data & licenses

- **代码**：MIT（见 [`LICENSE`](LICENSE)；数据/权重附加声明见 [`NOTICE`](NOTICE)）
- **HC3 英文版样本**（Hello-SimpleAI）：CC-BY-SA 及更严格源协议；本项目仅分发抽样子集（920 条），**不重新分发 73 MB 原始全集**（`data/raw/all.jsonl` 已被 `.gitignore` 排除，获取方式见 [`data/SOURCES.md`](data/SOURCES.md)）；finance 域源数据 License 标注 Unknown，发布前需确认
- **模型权重**：不随仓库分发（`models/` 已 `.gitignore`），通过 `tools/download_models.py` 从 ModelScope / hf-mirror 下载并按 `tools/models_manifest.json` 校验 SHA-256；注意 RADAR-Vicuna-7B 为非商用许可（继承 Vicuna-7B v1.1），MAGE 为 Apache-2.0，GPT-2 / distilgpt2 / t5-small 按其原始许可使用

---

## 引用 / Citation

实验方法与文献数值的出处见 [`references.bib`](references.bib)（16 条）与 [`data/literature_benchmarks.md`](data/literature_benchmarks.md)（逐条标注出处）。若引用本仓库的实验数据，请同时引用仓库地址与所引用的原始论文（GLTR / DetectGPT / Fast-DetectGPT / Binoculars / RADAR / MAGE / Kirchenbauer / HC3 等）。

---

## English summary

This project is a reproducible, survey-driven study of open-source AI-text detectors, evasion attacks, and watermarking, with a teaching-oriented "de-AI-flavor" CLI and a five-level evidence-chain adjudication workflow for teachers.

- **Corpus**: 920 paired human-vs-ChatGPT-3.5 samples from HC3 (460 pairs; 744 test / 176 calibration across 5 genres; question-level split; open_qa augmented to 60 pairs via a documented length-floor relaxation).
- **Real CPU experiments with eight detectors** (GLTR-lite, GPT-2 perplexity baseline, a self-implemented Fast-DetectGPT from arXiv:2310.05130, OpenAI RoBERTa, HC3 RoBERTa, RADAR, MAGE, and a weak gpt2/distilgpt2 Binoculars proxy): in-domain HC3 classifier reaches AUROC 0.9999 / TPR 100%; self-implemented Fast-DetectGPT 0.9935 / 92.7%; AUROC ranges down to 0.87 (RADAR, whose calibrated TPR is only 1.3% because the calibration set has just 88 human samples — a concrete demonstration of small-calibration-set threshold instability).
- **Unicode structural evasion** (1116 evaded AI texts × 8 detectors = 8928 scores): 2–10% homoglyph substitution collapses the perplexity baseline (AUROC 0.992 → 0.038), while classifier detectors survive light/medium perturbations and all but one lose all threshold-TPR at 10% heavy perturbation.
- **False positives are systematic**: 22 of 372 human texts cross at least one of the eight calibrated thresholds (26 flags; 73% in wiki/medicine/finance genres, plus 4 short open_qa answers); statistical/curvature detectors partially share the same failure mode.
- **Watermarking**: a Kirchenbauer-style GPT-2 watermark survives 50% copy-paste mixing (TPR 90%) but fails at 25% (TPR 5%); human false-positive 0/20.
- **Self-implemented DetectGPT-lite** reverses on ChatGPT text when scored by GPT-2 (black-box scorer mismatch), while being directionally correct on GPT-2-generated text — evidence that zero-shot curvature detectors must be bound to the generator model.
- **Honest substitution registry** (`report/substitutions.md`): official Fast-DetectGPT/DetectGPT, SynthID-Text, official Binoculars, API-based paraphrase attacks and GitHub release are either reproduced with documented substitutes (literature numbers, proxies) or deferred — no unrun numbers are presented as real experiments. Literature citations were cross-checked (two arXiv entries added; one misattribution corrected).
- **Deliverables**: `tools/deai_tool` (teaching CLI with mandatory AI-use declaration), `report/judgment_workflow.md` (five-level evidence chain, three risk tiers, never binary "cheating" verdicts), `report/ethics_report.md`, `report/flaw_analysis.md`, and `PROGRESS.md`/`GATES.md` with item-by-item evidence.

> （注：文档部分内容可能由 AI 生成）
