# ai-text-detection-study

**开源文本 AI 检测与「去 AI 味」规避对照实验**
*Open-source AI-text detectors, evasion experiments, and a teaching-oriented de-AI-flavor tool — with a multi-signal adjudication workflow.*

> ⚠️ **核心结论 / Key message**：检测结果只能作为启动进一步核查的线索，**不能直接认定作弊**。
> Any detector score is only a weak signal that justifies further evidence gathering — never, by itself, proof of misconduct.
> 依据见 `report/flaw_analysis.md` 与 `report/ethics_report.md`。

## 实验结果摘要（真实数据） / Results at a glance (real runs)

| 实验 | 结果 | 数据/图 |
| --- | --- | --- |
| 基础检测（HC3：ChatGPT-3.5 vs 人类，744 条测试集，**8 个检测器真实运行**） | hc3 **AUROC 0.9999** / TPR 100%；gltr_lite 0.9940 / 84.4%；fast_detect_gpt（自实现）0.9935 / 92.7%；ppl_baseline 0.9924 / 78.5%；mage 0.9897 / 84.7%；openai 0.9807 / 64.8%；radar 0.8652 / 1.3%（阈值 0.9988，小校准集下 TPR 不稳）；binoculars_lite（代理）0.6003 / 0.8% | `data/results_basic.csv`（5952 行）、`figures/out/fig_roc.png` |
| 短文本偏科 | open_qa（扩充后 104 条）TPR：openai 46.2% 为各文体最低；short(<700) vs long(>1000) 的 TPR：openai 36.7% vs 73.3%、ppl 51.0% vs 85.8%、gltr 63.3% vs 87.5% | `data/metrics.csv` |
| 真实误报 | 8 个检测器在 372 条人类文本中越阈 22 条（26 次），wiki_qa 11 + medicine_qa 4 + finance_qa 1 占 73%（另有 open_qa 4）；统计/曲率类部分同源 | `data/false_positive_cases.csv` |
| Unicode 结构性规避（1116×8 真实结果） | 2%/5%/10% 同形字：ppl_baseline 0.861/0.530/**0.038**；gltr_lite 0.476/0.344/0.131；openai light 即 0.432；radar 0.777/0.638/0.279；mage 0.954/0.836/0.443；hc3 0.995/0.974/0.523；fast_detect_gpt 0.942/0.879/**0.731**（heavy 排序最稳，但阈值下 TPR 仅 6.2%） | `data/results_evaded.csv`（8928 行）、`figures/out/fig_heatmap.png` |
| 水印生成 + 混排攻击（20 条 GPT-2 真实生成 × 1600 次试验） | 原文/75%/50%/25% 水印占比：TPR 100%/100%/90%/**5%**；人类误报 0/20 | `data/watermark_decay.csv`、`figures/out/fig_watermark_decay.png` |
| 文献对照（未复现的检测器与改写攻击） | Fast-DetectGPT 黑盒 0.9338、DIPPER 使 DetectGPT 70.3%→4.6% 等；自实现 DetectGPT-lite 冒烟显示 GPT-2 打分对 ChatGPT 文本方向反向（黑盒失配） | `data/literature_benchmarks.md` |

**边界声明 / Limitations**：真实实验文本为 ChatGPT-3.5 时代文本（HC3 样本库 920 条，其中 open_qa 的 44 对为补足 G1-1 放宽长度下限 300 字符后追加，其人类回答偏短导致部分误报与长度偏科，见 `report/flaw_analysis.md` §0）；AUROC 不可外推至 GPT-4 及更新模型（hc3 的 0.9999 是域内同分布结果）；校准集仅 88 条人类样本，radar 等检测器的 TPR@FPR=1% 对校准样本高度敏感；8 个检测器（含按论文自实现的 fast_detect_gpt，GPT-2 对）已在本机 CPU 真实运行，但官方 Fast-DetectGPT 原实现、官方 DetectGPT（仅自实现 lite 版冒烟，黑盒失配方向反向）、SynthID-Text（PyPI 包依赖 jax[cuda] 无法在 Windows CPU 安装）与官方 Binoculars（Falcon-7B 对，需 GPU）未复现，其数值引自文献（逐条标注出处）；`binoculars_lite` 是 gpt2/distilgpt2 代理对，方向分文体不一致，不能代表官方 Binoculars。权重下载与 SHA-256 校验见 `survey/notes.md` 与 `tools/download_models.py`；无法在本机环境完成的项目（SynthID-Text、官方 Binoculars/DetectGPT、API 改写手段、GitHub 推送）的替代方案与残余风险见 `report/substitutions.md`。

## 快速开始 / Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # 完整实验依赖
./run_all.sh                             # ① 无依赖自测链（水印统计/unicode/合成数据管线）
```

自测链无需 torch（验证管线正确性）。真实实验分三步：

```bash
# ② 基础检测（需 torch/transformers + 本地权重；权重的下载来源、SHA-256 校验与本地路径环境变量见 survey/notes.md）
python3 src/run_detector.py --detectors openai,hc3,radar,mage,ppl_baseline,gltr_lite,fast_detect_gpt,binoculars_lite \
    --calibration data/calibration.jsonl --input data/samples.jsonl --output data/results_basic.csv
python3 src/calibrate.py --results data/results_calibration.csv   # 阈值只用校准集
python3 src/evaluate.py --results data/results_basic.csv

# ③ 规避与水印（unicode 离线可跑；改写类手段需 OPENAI_* 环境变量）
python3 src/evaders/run_evaders.py --evaders unicode --input data/samples.jsonl --output data/evaded_pairs.jsonl
python3 src/watermark/generate_samples.py --model models/gpt2 --n 10 --start-index 0
python3 src/watermark/mix_attack.py --samples data/watermark_samples.jsonl --humans data/calibration.jsonl

# ④ 教学工具
python3 tools/deai_tool/deai.py --demo
```

全部图表一键重生成：`python3 figures/fig_roc.py`（每图一脚本）。

权重不随仓库分发：`python3 tools/download_models.py --verify` 校验本地 `models/`（清单 `tools/models_manifest.json`，逐文件 SHA-256），不带 `--verify` 时按清单从 ModelScope / hf-mirror 下载缺失模型。

## 目录结构 / Structure

```
├── README.md / GATES.md / PROGRESS.md   # 说明 / 各阶段门禁 / 进度与证据登记
├── run_all.sh                            # 自测链 + 真实实验命令模板
├── survey/                               # 调研：10 个检测器/水印方案原理对比、冒烟指引
├── data/                                 # HC3 样本库（920 条 = 460 对）、真实实验数据、文献对照、数据许可
├── src/                                  # 检测管线（8 个全量检测器适配器 + detectgpt_lite 冒烟）、校准、评测、6 种规避手段、水印
├── figures/                              # 6 个图表脚本 + 输出（真实 + demo 各 6 张）
├── tools/deai_tool/                      # 「去 AI 味」教学辅助工具（CLI，内置 AI 使用声明）
├── tools/download_models.py              # 权重下载与 SHA-256 校验（清单 tools/models_manifest.json）
└── report/                               # 缺陷归因 / 教师端研判流程 / 伦理报告 / 替代方案登记（substitutions.md）
```

## 工程纪律 / Engineering discipline

- **数据诚实性**：合成/模拟数据全部隔离在 `data/demo/`，文件名与内容均标注，绝不冒充实验结果
- **门禁制开发**：S0–S7 每阶段有可勾选的检查项（`GATES.md`），进度与证据登记在 `PROGRESS.md`
- **防数据泄漏**：阈值只来自校准集（`calibrate.py`），测试集禁止参与调参
- **防静默失败**：检测管线逐条出分，失败显式记录

## 数据来源与许可 / Data & licenses

- HC3 英文版（Hello-SimpleAI）：CC-BY-SA 及更严格源协议，见 `data/SOURCES.md`；本项目仅分发抽样子集与获取命令
- 代码：MIT（见 LICENSE）；模型权重（GPT-2）按其原始许可使用，不随仓库分发

## 引用 / Citation

实验方法与文献数值的出处见 `references.bib` 与 `data/literature_benchmarks.md`（逐条标注）。

---

### English summary

This project surveys 10 open-source AI-text detectors and watermarking schemes, builds a paired human-vs-ChatGPT corpus from HC3 (920 samples = 460 pairs, question-level calibration/test split; open_qa augmented via a length-floor relaxation of 300 chars to meet the per-genre minimum), and runs real CPU experiments with eight detectors (GLTR-lite, GPT-2 perplexity baseline, a self-implemented Fast-DetectGPT, OpenAI RoBERTa, HC3 RoBERTa, RADAR, MAGE, and a weak gpt2/distilgpt2 Binoculars proxy): on ChatGPT-3.5 text AUROC ranges from 0.87 (RADAR; its calibrated TPR is only 1.3% because the calibration set has just 88 human samples) to 0.9999 (HC3, in-domain), while the statistically-motivated detectors collapse under invisible Unicode perturbations (AUROC down to 0.04 for the perplexity baseline); classifier detectors are more robust at light/medium perturbations but all collapse at heavy (10%) perturbation; a Kirchenbauer-style watermark survives 50% copy-paste mixing (TPR 90%) but fails at 25% (TPR 5%). Literature-reported numbers cover the detectors and paraphrase attacks we could not reproduce offline (official Fast-DetectGPT and DetectGPT repositories, SynthID-Text, official Binoculars); a self-implemented DetectGPT-lite smoke test reverses on ChatGPT text because the GPT-2 scorer is not the generator. Deliverables include a teaching-oriented "de-AI-flavor" CLI (with a mandatory AI-use declaration), a five-level evidence-chain adjudication workflow for teachers, and an ethics report concluding that detector scores must never be used as sole proof of misconduct.


> （注：文档部分内容可能由 AI 生成）