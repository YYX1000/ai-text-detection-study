# 文献公开数据对照表（S4 · 未能沙箱复现的检测器与规避手段）

> 说明：以下数据全部来自已核实的论文公开结果，逐条标注出处；与本项目沙箱真实实验（ppl_baseline / gltr_lite / unicode 规避 / 水印混排）互为对照。引用编号对应 references.bib。

## 1. 检测器基础性能（文献报告值）

| 检测器 | 指标 | 数值 | 条件 | 出处 |
| --- | --- | --- | --- | --- |
| Fast-DetectGPT | AUROC（黑盒） | 0.9338 | 检测 ChatGPT/GPT-4 生成文本 | [bao2024fastdetectgpt] 官方 README 对比表 |
| Fast-DetectGPT | AUROC（白盒） | 0.9887 | 5 个源模型平均 | [bao2024fastdetectgpt] |
| DetectGPT | AUROC（黑盒） | 0.7225 | 检测 ChatGPT/GPT-4 文本（替代模型打分） | [bao2024fastdetectgpt] 基线对比 |
| DetectGPT | AUROC | 0.95 | GPT-NeoX 生成假新闻（白盒） | [mitchell2023detectgpt] 摘要 |
| Binoculars | TPR @ FPR=0.01% | >90% | ChatGPT 等多模型、多文档类型、零训练 | [hans2024binoculars] 摘要 |
| MAGE | 检出率 | 86.54% | OOD 新模型（GPT-4）文本 | [li2024mage] |
| 7 个检测器（RADAR / Wild / T5Sentinel / Fast-DetectGPT / PHD / LogRank / Binoculars） | TPR @ FPR=1% | 部分场景最低 0% | 未见过的模型/领域 + 对抗提示（OOD 实测；**该文未评测 OpenAI RoBERTa**） | [tufts2024practical] arXiv:2412.05139《A Practical Examination of AI-Generated Text Detectors for Large Language Models》 |

## 2. 改写类规避效果（文献报告值）

| 规避手段 | 目标检测器 | 效果 | 出处 |
| --- | --- | --- | --- |
| DIPPER（11B 改写模型） | DetectGPT | 检出率 70.3% → 4.6%（FPR 固定 1%） | [krishna2023dipper] 摘要 |
| DIPPER | GPTZero / OpenAI 分类器 / 词表水印 | 同样被显著击穿（定性结论） | [krishna2023dipper] |
| 通用 paraphrase | 各类检测器 | AUROC 随改写强度增加显著滑向 0.5 | [sadasivan2023paraphrasing] |
| 对抗改写 Adversarial Paraphrasing（OpenAI-RoBERTa-Large 引导） | RADAR / Fast-DetectGPT | TPR@1%FPR 降低 64.49% / 98.96% | [cheng2025adversarial] arXiv:2506.07001（简单 paraphrase 反而使 RADAR T@1%F 升 8.57%；对抗训练检测器仍可被绕过） |

## 3. 水印鲁棒性（文献报告值）

| 攻击 | 效果 | 出处 |
| --- | --- | --- |
| DIPPER / GPT-3.5 改写 Kirchenbauer 水印文本 | AUC 下降 0.05–0.15；约 600 token 时 AUC 恢复 >0.9 | [kirchenbauer2024reliability] 正文 |
| 人工动机性改写 | 平均约 800 token（FPR 1e-5）仍可检出 | [kirchenbauer2024reliability] |
| copy-paste 混排（25% 水印分散 3 处） | 200 token 时 AUC 跌破 0.7 | [kirchenbauer2024reliability]（与本项目混排实验相互印证） |
| AI 改写 SynthID-Text 水印文本 | 论文报告仍可识别；长文本鲁棒性显著更强 | [dathathri2024synthid]（二手转述，全文复核待办） |

## 4. 与本项目真实实验的交叉验证

- 本项目 GLTR-lite / 困惑度基线在 HC3（ChatGPT-3.5）上 AUROC 0.996 —— 与文献「GPT-3.5 时代文本对统计检测器近乎透明」一致；也意味着对 GPT-4 及更新模型不可直接外推（[sadasivan2023paraphrasing] 的分布漂移警告）。
- 本项目混排攻击 25% 水印占比时 TPR 降至 5% —— 与 [kirchenbauer2024reliability]「混排比改写更有效」结论方向一致。
- 本项目 unicode 扰动使统计检测器 AUROC 崩塌（0.996→0.04）—— 文献少有讨论的攻击面，但零宽字符可正则检出、同形字可规范化恢复，防御成本低（详见 report/flaw_analysis.md §1.3）。


> （注：文档部分内容可能由 AI 生成）