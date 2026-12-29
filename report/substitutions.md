# 替代方案登记（Substitutions）

> 原则：**绝不伪造"真实跑过"的数据**。任何无法在本机环境完成的项目，要么用明确标注的替代方案（代理模型 / 文献公开数据 / 模拟管线验证），要么保留为剩余待办。本表与 `PROGRESS.md` 的「有条件通过登记」「替代方案登记」对应。
>
> 登记日期：2026-12-29。环境约束：Windows 11，CPU-only（18 逻辑核，31.6 GB 内存，无 GPU），`huggingface.co` / `github.com` 直连不可达，无 `OPENAI_*` API 凭据。

| 编号 | 原要求 / 原计划 | 阻塞原因 | 替代方案 | 替代证据位置 | 残余风险 |
| --- | --- | --- | --- | --- | --- |
| S-01 | SynthID-Text 水印冒烟与复现（G0-2） | PyPI `synthid-text 0.2.1` 硬依赖 `jax[cuda]` + `numpy==1.26`，Windows CPU 装不上；官方 notebook 需 Linux/Colab | 以已真实运行的 Kirchenbauer 水印实验（20 条 GPT-2 真实生成 + 4 级混排 × 400 次试验）作为"水印复现"实测证据；SynthID 定量结论引用文献 [dathathri2024synthid]（二手转述，已在文献表标注待全文复核） | `data/watermark_samples.jsonl`、`data/watermark_decay.csv`、`data/literature_benchmarks.md` §3、`survey/notes.md` 放弃项 | 本项目未实测 SynthID；其"抗改写"结论未经本项目验证 |
| S-02 | 官方 Binoculars（Falcon-7B × 2）冒烟（G0-2） | 本机无 GPU，fp16 需 ≥28 GB 显存；HF Space 直连不可达 | `binoculars_lite` 代理（gpt2/distilgpt2 交叉困惑度比，已全量真实运行并标注**不可代表官方模型**：AUROC 0.60、分文体方向不一致）；官方性能引用文献 [hans2024binoculars]（TPR@FPR=0.01% >90%） | `data/results_basic.csv`（binoculars_lite 行）、`report/flaw_analysis.md` §1.1/§3、`data/literature_benchmarks.md` §1 | 代理结果不可外推到官方 Binoculars；官方模型未在本项目运行 |
| S-03 | 官方 Fast-DetectGPT 仓库 / 论文级模型对（G0-2、G2） | `github.com` 直连超时；论文级精度需 gpt-neo-2.7B / llama3-8b 模型对 + GPU | 按论文 arXiv:2310.05130 Algorithm 1 + Appendix B 解析解在 `src/run_detector.py` 自实现 `fast_detect_gpt`（GPT-2 对，单次前向），全量真实运行（测试 744 / 校准 176 / 规避 1116，0 失败）；论文数值（黑盒 0.9338 / 白盒 0.9887）列为对照 | `data/results_basic.csv`、`data/results_evaded.csv`（fast_detect_gpt 行）、`survey/notes.md` 冒烟表、`data/literature_benchmarks.md` §1 | 自实现 + GPT-2 对的数值不可与论文更强模型对直接对标（已注明） |
| S-04 | 官方 DetectGPT（k=100 次扰动 + T5-large）冒烟与全量（G0-2、G3） | `github.com` 不可达；CPU 上单条约 30 s（k=20），全量 666 条需数十小时 | 按论文 arXiv:2301.11305 Algorithm 1 自实现 `detectgpt_lite`（GPT-2 打分 + t5-small mask-filling，k=20），仅做 10 条冒烟 + 3 条 GPT-2 文本白盒方向验证；全量改写攻击结论引用文献 [krishna2023dipper]（DIPPER 使 DetectGPT 70.3%→4.6%）与 [cheng2025adversarial] | `survey/notes.md` 冒烟表 DetectGPT 行、`report/flaw_analysis.md` §1.5、`data/literature_benchmarks.md` §2 | 无 DetectGPT 全量实测；已有冒烟显示 GPT-2 打分对 ChatGPT 文本方向反向（黑盒失配），仅作原理层归因 |
| S-05 | 4 种 LLM API 改写规避手段（prompt_rewrite / paraphrase / backtranslate / cross_model_rewrite）的实测（G3-1~4） | 无 `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `MODEL_NAME`，无法调用改写模型 | 代码全部已实现（操作定义 + 强度参数 + 统一管线 + SBERT/降级语义过滤，配好 `OPENAI_*` 即可跑）；本项目的真实规避实测采用 unicode 结构性扰动（1116 条 × 8 检测器）与水印混排；改写类效果用文献公开数据对照：[krishna2023dipper]（DIPPER）、[sadasivan2023paraphrasing]（通用 paraphrase）、[cheng2025adversarial]（对抗改写 64.49% / 98.96%） | `src/evaders/*.py`、`data/results_evaded.csv`（unicode × 8）、`data/literature_benchmarks.md` §2、`report/flaw_analysis.md` §2 | 改写类手段无本项目实测数据；SBERT ≥0.7 过滤只在代码层就绪（unicode 按构造豁免，未在真实改写上检验保留率） |
| S-06 | 水印"改写强度"衰减曲线（≥3 级改写强度，G3-5） | 需要 LLM 改写（同 S-05） | 真实产出 4 级水印占比混排衰减曲线（原文/75%/50%/25%：TPR 100/100/90/5%，人类误报 0/20）；`run_watermark_experiment.py --synthetic` 的改写强度模拟仅用于管线与图脚本验证（输出在 `data/demo/`，已标注不作为结论）；文献对照（改写后 AUC 降 0.05–0.15、约 600 token 恢复 >0.9） | `data/watermark_decay.csv`、`figures/out/fig_watermark_decay.png`、`data/demo/watermark_decay_demo.csv`、`data/literature_benchmarks.md` §3 | 真实改写强度下的水印衰减曲线未产出；现有曲线是混排强度而非改写强度 |
| S-07 | 人工轻度润色（第 6 种规避手段，human_polish） | 需要真人润色并记录撰写者/耗时 | 保留操作规程（强度分级 + 记录要求）与绕过成本分析中的定性说明；不做数值实测，登记为剩余工作 | `src/evaders/human_polish.md`、`report/flaw_analysis.md` §3 | 人工润色成本与效果无本项目数据 |
| S-08 | 多模型切片与人工手写人类对照文本（G1 扩展项，非 G1 硬性） | 需 API 生成多模型文本 + 4 文体×6 题真人撰写 | 未替代：样本库仍为单一模型 `chatgpt-gpt-3.5` vs HC3 人类（920 条）；模板与脚手架（`config/prompt_templates.json`、`src/generate_ai_samples.py`）就绪，登记为剩余待办 | `data/SOURCES.md`、`config/prompt_templates.json`、`LOCAL_TASKS.md` §2–3 | 结论只覆盖 ChatGPT-3.5 时代文本与 HC3 人类文本，不含 GPT-4/Claude/Qwen 切片 |
| S-09 | GitHub 发布（G7） | 需要项目成员的 GitHub 账号与远程仓库 | **已解除（2026-12-29）**：使用项目成员 GitHub 账号 `YYX1000` 推送公开仓库 https://github.com/YYX1000/ai-text-detection-study （main 分支；`.gitignore` 排除 `models/`、`.venv/` 与 `data/raw/all.jsonl` 原始全集）；LICENSE 署名更新为 © 2026 YYX1000 and ai-text-detection-study contributors | GitHub 仓库、本地 git 历史、LICENSE | 无（已真实发布） |

## 替代方案的边界声明

1. 凡标 **[真实]** 的数值均来自本项目在本机 CPU 上的实际运行（`data/results_*.csv` 可逐行复核）；
2. 凡标 **[文献]** 的数值来自已核实的论文公开数据（`references.bib` / `data/literature_benchmarks.md`，另见 2026-12-29 对 arXiv:2412.05139 误引的修正记录）；
3. `data/demo/` 下的合成/模拟数据仅用于验证管线，文件名与内容均标注 demo，**绝不冒充实验结果**；
4. 若后续具备 GPU / Linux / API 环境，按 `LOCAL_TASKS.md` 与 `PROGRESS.md` 的复查计划逐项补跑并替换本表中的对应替代项。
