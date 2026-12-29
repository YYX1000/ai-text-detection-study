# PROGRESS · 进度与门禁追踪

## 阶段门禁状态

| 阶段 | 门禁 | 状态 | 完成日期 | 证据 | 备注 |
| --- | --- | --- | --- | --- | --- |
| S0 调研准备 | G0 | 通过 | 2026-12-29 | survey/detector_comparison.md（G0-1）；survey/notes.md（G0-2 冒烟表 + G0-3）；report/substitutions.md（S-01~S-04）；references.bib（16 条，G0-4） | G0-1/3/4 已完成（10 方案对比表、资源评估、16 条文献）；G0-2：本机实测 10 项中 9 项有运行记录（OpenAI / HC3 / RADAR / MAGE / GLTR-lite / binoculars_lite 代理 / Fast-DetectGPT 自实现 全量 AUROC 0.9935 / DetectGPT-lite 冒烟（黑盒失配方向反向）/ Kirchenbauer）；剩余两项按 GATES「替换实现不可用项」条款以替代方案收口：SynthID-Text → S-01（Kirchenbauer 实测 + 文献 [dathathri2024synthid]），官方 Binoculars → S-02（lite 代理 + 文献 [hans2024binoculars]）；另 S-03/S-04 为官方 Fast-DetectGPT/DetectGPT 的替代登记 |
| S1 样本库构建 | G1 | 通过 | 2026-12-29 | data/samples.jsonl（744 条）+ data/calibration.jsonl（176 条）+ data/build_log.md | v2：920 条（460 对）、配对率 100%、长度中位差异 27.9%<30%、schema/切分隔离校验通过；2026-12-29 用 `build_samples.py --augment-openqa` 仅为 open_qa 放宽长度下限（300–1200 字符）追加 44 对（原 16 对 → 60 对；测试 +78 条 / 校准 +10 条），原有 832 条 id 与切分不变；G1-1~5 硬性项满足（备注：open_qa 内人类回答偏短、长度分布不匹配，已记录于 flaw_analysis §0；多模型切片与人工手写对照文本属 S1 扩展项，不在 G1 硬性项内） |
| S2 基础检测实验 | G2 | 通过 | 2026-12-29 | data/results_basic.csv（5952 行真实结果 = 744×8）+ data/results_calibration.csv（1408 行 = 176×8）+ data/metrics.csv（88 行）+ figures/out/fig_roc/scores/metrics.png | 8 个已实现检测器全量（0 失败，阈值严格来自 176 条校准集）：hc3 AUROC 0.9999/TPR 100%；gltr_lite 0.9940/84.4%；fast_detect_gpt（自实现）0.9935/92.7%；ppl_baseline 0.9924/78.5%；mage 0.9897/84.7%；openai 0.9807/64.8%；radar 0.8652/1.3%（阈值 0.9988，小校准集下不稳定）；binoculars_lite 代理 0.6003/0.8%；G2-1~4 硬性项满足；备注：官方 Binoculars / 官方 Fast-DetectGPT 原实现因 GPU/网络未跑（文献对照），fast_detect_gpt 为按论文自实现 |
| S3 规避对照实验 | G3 | 有条件通过 | 2026-12-29 | data/results_evaded.csv（8928 行真实 = 1116×8）+ fig_heatmap/evade_bar.png + data/watermark_samples.jsonl（20 条真实生成）+ data/watermark_decay.csv + fig_watermark_decay.png + report/substitutions.md（S-05~S-07） | 真实完成：unicode 3 强度 × 8 检测器矩阵（ppl 0.861/0.530/0.038；gltr 0.476/0.344/0.131；openai 0.432/0.499/0.465；radar 0.777/0.638/0.279；mage 0.954/0.836/0.443；hc3 0.995/0.974/0.523；fast_detect_gpt 0.942/0.879/0.731）、水印生成与混排攻击（4 级占比）；未实测项以替代方案收口：4 种 API 改写手段（S-05：代码就绪 + 文献 [krishna2023dipper][sadasivan2023paraphrasing][cheng2025adversarial] 对照）、水印改写强度衰减（S-06：混排衰减曲线 + `--synthetic` 管线验证 + 文献）、人工润色（S-07：规程）；风险与复查计划见「有条件通过登记」 |
| S4 缺陷归因分析 | G4 | 通过 | 2026-12-29 | report/flaw_analysis.md + data/false_positive_cases.csv（22 条）+ data/literature_benchmarks.md + references.bib | G4-1：8 检测器越阈人类文本 22 条（26 次），wiki_qa 11 + medicine_qa 4 + finance_qa 1（73%），另有 open_qa 4，逐条分数与归因；G4-2：漏报归因覆盖 8 检测器（unicode 真实数据）＋改写类按检测器类别归因（文献，见 §2/§3，替代 S-05），§1.5 给出 DetectGPT-lite 黑盒失配的原理层归因；G4-3：每条结论引用数据文件或文献编号，文献误引已修正（arXiv:2412.05139 不含 OpenAI RoBERTa）并新增 [tufts2024practical]/[cheng2025adversarial]；残余：含 GPT-4 文本的误报案例待扩充 |
| S5 工具与研判流程 | G5 | 通过 | 2026-12-28 | tools/deai_tool/deai.py（真实运行验证）+ report/judgment_workflow.md | CLI 原型可运行（ChatGPT/人类样本判读均正确）；AI 使用声明固定输出（G5-2）；五级证据链 + 分级判定 + 硬性规则完整 |
| S6 风险伦理报告 | G6 | 通过 | 2026-12-28 | report/ethics_report.md | 六大主题全覆盖，每条论述标注 [真实]/[文献] 来源；结论含 6 条可执行建议与技术边界声明 |
| S7 开源仓库交付 | G7 | 通过 | 2026-12-29 | 公开仓库 https://github.com/YYX1000/ai-text-detection-study ；README（双语+结果摘要+图表）、LICENSE（纯 MIT 文本，© 2026 YYX1000 and contributors；数据/权重附加声明在 NOTICE）、run_all.sh 自测链验证通过、图表脚本一一对应、tools/download_models.py + models_manifest.json | G7-1~5 满足（自测链一键复现、图表脚本一一对应、数据许可与来源标注完整、README 双语含真实结果与复现步骤、MIT 协议与作者署名就位）；已推送 GitHub 公开仓库（main 分支）；.gitignore 排除 models/、.venv/、data/raw/all.jsonl |

状态取值：`未开始` / `进行中` / `通过` / `有条件通过`（仅限非硬性项，须记录风险与补偿措施）

## 里程碑

| 周次 | 里程碑 | 就绪评分项 | 状态 |
| --- | --- | --- | --- |
| 第 1 周末 | 检测器全部跑通，样本库 ≥ 500 条 | 地基 | ☑（样本库 920 条达标；9/10 有本机运行记录，SynthID 与官方 Binoculars 以替代方案 S-01/S-02 收口） |
| 第 2 周末 | 全量检测数据 + 基础图表完成 | 30 分部分 | ☑（8 检测器 × 744 条全量 + ROC/分数/指标图） |
| 第 3 周末 | 规避矩阵数据 + 热力图 + 水印衰减曲线 | 30 分部分 | ☑（unicode×8 矩阵 + 热力图 + 水印混排衰减曲线；改写类手段待 API） |
| 第 4 周末 | 流程图 + 工具原型 + 伦理报告初稿 | 40 分部分 | ☑（report/judgment_workflow.md + tools/deai_tool + report/ethics_report.md） |
| 第 5 周末 | 开源仓库发布 | +10 分 | ☑（2026-12-29 已推送 https://github.com/YYX1000/ai-text-detection-study ） |

## 有条件通过登记

| 日期 | 门禁 | 未过项 | 风险 | 补偿措施 | 复查计划 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-29 | G3 | 4 种 API 改写手段未实测（S-05）；水印改写强度衰减未跑（S-06）；人工润色仅规程（S-07） | 改写鲁棒性结论仅有文献依据；SBERT ≥0.7 过滤未在真实改写上检验保留率 | 代码全部就绪（配好 `OPENAI_*` 即可运行）；按 `data/literature_benchmarks.md` 文献公开数据对照并逐条标注出处；替代登记见 `report/substitutions.md` | 有 API 环境后执行 `run_all.sh` S3 命令补跑、替换替代项并更新 G3 |
| 2026-12-29 | G7 | ~~未推送 GitHub 远程~~ → 2026-12-29 已推送公开仓库；官方 Binoculars / SynthID-Text 未实测（S-01/S-02，已在 G0 替代收口） | 文献数值非本项目实测 | 已发布公开仓库 https://github.com/YYX1000/ai-text-detection-study ；文献数值逐条标注出处 | 有 GPU/Linux 环境时补跑替代项并替换登记 |

## 替代方案登记（摘要，全文见 `report/substitutions.md`）

| 编号 | 原要求 | 替代方案 | 残余风险 |
| --- | --- | --- | --- |
| S-01 | SynthID-Text 冒烟/复现 | Kirchenbauer 水印实测 + 文献 [dathathri2024synthid] | SynthID 未实测 |
| S-02 | 官方 Binoculars | binoculars_lite 代理（已标注不可代表官方）+ 文献 [hans2024binoculars] | 官方模型未运行 |
| S-03 | 官方 Fast-DetectGPT / 更大模型对 | 按论文自实现 fast_detect_gpt（GPT-2 对，全量真实运行）+ 文献对照 | 数值不可与论文模型对标 |
| S-04 | 官方 DetectGPT 全量 | detectgpt_lite 冒烟 + 白盒方向验证 + 文献 [krishna2023dipper][cheng2025adversarial] | 无全量实测；黑盒失配方向反向 |
| S-05 | 4 种 API 改写规避实测 | 代码就绪 + 文献对照（unicode 规避为唯一实测规避手段） | 改写类无本项目实测 |
| S-06 | 水印改写强度衰减曲线 | 4 级混排衰减真实曲线 + `--synthetic` 管线验证（demo）+ 文献 | 改写强度曲线未产出 |
| S-07 | 人工润色 | 操作规程 + 定性成本说明 | 无数值实测 |
| S-08 | 多模型切片 / 人工对照文本 | 未替代（登记为扩展待办，脚手架就绪） | 结论仅覆盖 ChatGPT-3.5 vs HC3 人类 |
| S-09 | GitHub 发布 | **已解除**：2026-12-29 推送至 https://github.com/YYX1000/ai-text-detection-study （公开仓库，main 分支） | — |

> （注：文档部分内容可能由 AI 生成）