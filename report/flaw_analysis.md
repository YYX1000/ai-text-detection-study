# 检测工具缺陷归因分析（S4 · 门禁 G4）

> 数据来源分两类，全部逐条标注：
> **[真实]** 本项目沙箱环境真实实验（CPU，HC3 样本库 920 条，见 data/results_basic.csv 等）
> **[文献]** 已核实论文公开数据（见 data/literature_benchmarks.md 与 references.bib）

## 0. 本轮真实实验设置（可复现性）

- 样本：HC3 英文版同题配对库（人类 vs ChatGPT-3.5），测试集 744 条 / 校准集 176 条（合计 920 条 = 460 对），5 文体切片；主体长度窗口 500–1200 字符；配对率 100%，整体长度中位数 human 708 vs ChatGPT 982 字符（差异 27.9% < 30%）
- 检测器（真实运行，8 个；2026-12-28 补齐 5 个 HF 模型 + 自实现 fast_detect_gpt）：
  - 统计类：ppl_baseline（GPT-2 平均对数概率）、gltr_lite（top-10/top-100 占比 + 平均对数概率 + 逻辑回归，校准集拟合）
  - 分类器：openai（openai-community/roberta-base-openai-detector）、hc3（Hello-SimpleAI/chatgpt-detector-roberta）、radar（TrustSafeAI/RADAR-Vicuna-7B）、mage（yaful/MAGE，Longformer）
  - 零样本曲率：fast_detect_gpt（按论文 arXiv:2310.05130 Algorithm 1 + Appendix B 解析解自实现，采样=打分=本地 GPT-2；官方代码仓库 GitHub 不可达，非官方实现，论文级精度需更大模型对）
  - 代理模型：binoculars_lite（gpt2/distilgpt2 交叉困惑度比取负；**非官方 Binoculars**，官方 Falcon-7B 对因无 GPU 未跑，仅作管线演示）
  - 冒烟专用：detectgpt_lite（按 arXiv:2301.11305 Algorithm 1 自实现，GPT-2 打分 + t5-small 扰动，k=20；只在 10 条冒烟与 3 条 GPT-2 文本上验证，未进全量，见 §1.5）
- 阈值：校准集按 FPR=1% 反推（G2-2），测试集只评估。注意校准集只有 88 条人类样本，FPR≤1% 的阈值实际取"严格大于校准集人类最高分"，等价于校准集 FPR=0，**测试集 FPR 会高于 1%**，且阈值对单个校准样本高度敏感（见 §1.1）
- 硬件：Windows 11 / CPU（Intel64 Family 6 Model 170，18 逻辑核，31.6 GB 内存，无 GPU）；本地权重来自 ModelScope 与 hf-mirror，均已校验 SHA-256（见 `survey/notes.md`）
- 样本扩充记录（2026-12-29，G1-1）：v1 统一按 500–1200 字符过滤时 open_qa 仅 16 对（HC3 的 open_qa 人类回答中位数仅 158 字符，500 下限把候选筛光）。用 `python3 src/build_samples.py --augment-openqa` 仅对 open_qa 放宽长度下限到 300–1200，**追加** 44 对（测试 +78 条、校准 +10 条；open_qa 合计 60 对/120 条），原有 832 条的 id 与校准/测试切分保持不变；新增配对按 pair_id 的 SHA-256 哈希 8:2 切分、按回答 md5 去重、`--validate` 通过。新增 88 条全部补跑了 8 个检测器（`gltr_lite` 因逻辑回归依赖校准集，在 176 条新校准集上重拟合并重算全部 744 条测试样本）。副作用如实记录：open_qa 内人类回答普遍短于 ChatGPT 回答（长度分布不匹配），带来部分检测器误报上升与校准阈值跳变（见 §1.1/§1.2）

## 1. 本项目真实实验发现

### 1.1 基础检测性能与「偏科」[真实]

测试集 744 条（372 人类 + 372 ChatGPT），阈值来自校准集（`data/thresholds.json`，`data/results_basic.csv` 共 5952 行 = 744×8）：

| 检测器 | AUROC | TPR@FPR=1%（校准阈值） | F1 | 测试集误报数（FPR） | 校准阈值 |
| --- | --- | --- | --- | --- | --- |
| hc3 | 0.9999 | 100.0% | 0.988 | 9/372（2.4%） | 0.4818 |
| gltr_lite | 0.9940 | 84.4% | 0.913 | 2/372（0.5%） | 0.9326 |
| fast_detect_gpt（自实现） | 0.9935 | 92.7% | 0.960 | 2/372（0.5%） | 2.9581 |
| ppl_baseline | 0.9924 | 78.5% | 0.874 | 4/372（1.1%） | -2.4021 |
| mage | 0.9897 | 84.7% | 0.912 | 4/372（1.1%） | 1.0000 |
| openai | 0.9807 | 64.8% | 0.785 | 1/372（0.3%） | 0.9997 |
| radar | 0.8652 | 1.3% | 0.026 | 3/372（0.8%） | 0.9988 |
| binoculars_lite（代理） | 0.6003 | 0.8% | 0.016 | 1/372（0.3%） | -0.5192 |

读数要点：
- **fast_detect_gpt（GPT-2 对自实现）是统计/零样本类里最强的**：AUROC 0.9935、TPR 92.7%，仅一次前向即完成；但注意它是拿 GPT-2 给 ChatGPT-3.5 文本打分（跨模型），论文报告的黑盒 AUROC 0.9338 用的是更强模型对，本实现数值不可直接对标
- **HC3 分类器在本数据集上近乎完美**（AUROC 0.9999、TPR 100%）——但它就是在同分布 HC3 上微调的，HC3 本身就是测试文本的来源，这个数字只说明"域内检测"，**不能外推到其它模型/文体**（文献：多个检测器在 OOD 下 TPR@1%FPR 可低至 0% [tufts2024practical]）
- **高 AUROC ≠ 高 TPR，且阈值极不稳定**：radar AUROC 0.8652 但校准阈值下 TPR 仅 1.3%；openai AUROC 0.9807 但 TPR 64.8%。直接证据：2026-12-29 仅向校准集追加 5 对新 open_qa 后（人类校准样本 83→88 条），radar 阈值从 0.9950 跳到 0.9988（一个新人类样本得 0.9988），测试 TPR 从 20.1% 跌到 1.3%；gltr_lite 重拟合后阈值从 0.0020 变为 0.9326（人类最高分 0.9326），TPR 从 79.6% 升到 84.4%。**结论：在校准人类样本 <100 条时，「FPR=1% 阈值 + TPR@FPR1」应被视为不稳定估计，必须同时报告 AUROC、阈值与校准样本量**（每个检测器都打印了"human 仅 88 条，阈值不稳定"警告）
- **binoculars_lite 是失败的代理**：gpt2/distilgpt2 对的交叉困惑度比在 5 文体中方向不一致（eli5_explanation、open_qa 上 AI 高于人类，wiki/medicine/finance 上相反），整体 AUROC 0.60，**不能代表官方 Binoculars（Falcon-7B 对）**；原适配器还写反了方向（论文：分数越低越像机器），已修正为取负

切片发现（data/metrics.csv，88 行）：
- **短文本偏科**：open_qa（扩充后 104 条）在 openai 上 TPR 46.2% 仍是全部文体最低；gltr_lite 75.0%、ppl_baseline 71.2%、radar 1.9%、binoculars_lite 0% 也是各自文体中最低或接近最低。按长度切片更清晰：short(<700) vs long(>1000) 的 TPR —— openai 36.7% vs 73.3%、ppl_baseline 51.0% vs 85.8%、gltr_lite 63.3% vs 87.5%、fast_detect_gpt 79.6% vs 97.2%、mage 75.5% vs 90.9%；hc3 全长度 100%
- hc3 全部文体 TPR 100%；openai 在 finance_qa（56.3%）、open_qa（46.2%）最弱；fast_detect_gpt 在 medicine_qa（81.3%）最低；mage 在 finance_qa/wiki_qa（77.5%）最弱；radar 在阈值跳变后所有文体 TPR ≤3.8%
- **重要边界**：这是 ChatGPT-3.5 时代文本。文献一致表明 GPT-4 及更新模型的文本统计特征更接近人类，0.994–0.9999 的 AUROC 不可外推（[sadasivan2023paraphrasing]）

### 1.2 误报案例（真实，22 条跨 8 个检测器）[真实]

在全部 8 个检测器的校准阈值下，测试集 372 条人类文本中有 **22 条**被至少一个检测器判为 AI（检测器级越阈共 26 次；3 条被 ≥2 个检测器同时越阈），逐条分数与归因见 `data/false_positive_cases.csv`。

| 检测器 | 越阈人类文本数 | 文体分布 |
| --- | --- | --- |
| hc3 | 9 | wiki_qa 7、open_qa 2 |
| mage | 4 | wiki_qa 2、finance_qa 1、medicine_qa 1 |
| ppl_baseline | 4 | wiki_qa 2、open_qa 2 |
| radar | 3 | medicine_qa 2、finance_qa 1 |
| fast_detect_gpt（自实现） | 2 | wiki_qa 1、eli5_explanation 1 |
| gltr_lite | 2 | wiki_qa 1、open_qa 1 |
| openai | 1 | medicine_qa 1 |
| binoculars_lite（代理） | 1 | eli5_explanation 1 |

| 现象 | 归因 |
| --- | --- |
| 误报集中于百科/说明文与短问答 | 22 条中 wiki_qa 11 + medicine_qa 4 + finance_qa 1 = 16 条（73%），另有 open_qa 4 条：客观陈述、句式规整、低个人风格的人类写作，以及人类短口语回答（open_qa 人类回答中位数远短于 ChatGPT 回答），与 AI 文本分布重叠——「写作风格规整」与「写得简短口语」本身被惩罚 |
| 统计/零样本类部分同源 | ppl_baseline 与 gltr_lite 有 2 条完全重合（1 wiki_qa + 1 open_qa；gltr 另 1 条 open_qa，ppl 另 2 条 wiki_qa/open_qa 各不相同），fast_detect_gpt 的 2 条中 1 条（wiki_qa）与 ppl/gltr 重合——困惑度/曲率类信号高度相关，多检测器投票并不能消除这类误报 |
| 不同类检测器误报来源不同 | hc3 误报集中在 wiki_qa/open_qa（与 HC3 问答训练域重叠），radar/mage/openai 偏向 medicine_qa/finance_qa/wiki_qa（偏离 OpenWebText→Vicuna 训练域），统计类集中于 wiki_qa/open_qa；仅 3 条被 ≥2 个检测器同时标记（finance_qa 1 条被 radar+mage 同标，open_qa 1 条被 ppl+gltr 同标，wiki_qa 1 条被 ppl+gltr+fdg 同标）——**误报并非随机，而是系统性地惩罚特定写作风格**（对应伦理报告中的「模板化写作群体偏差」） |
| 校准阈值不稳定放大误报 | 校准集人类仅 88 条，hc3/ppl_baseline/mage 测试集 FPR（2.4%/1.1%/1.1%）超过名义 1%——小样本校准集下"多检测器投票"还会叠加误报；追加 open_qa 后 ppl_baseline 误报由 2 增至 4（新增 2 条短 open_qa 人类回答） |

门禁状态：G4-1（≥20 条逐条附分数与归因）**已满足**（22 条）；但样本仍仅限 HC3/ChatGPT-3.5，含 GPT-4 文本的误报案例待补充。

### 1.3 Unicode 结构性扰动的破坏力 [真实]

规避实验（1116 条规避 AI 文本 × 3 强度 × 8 个检测器 = 8928 条真实结果，见 `data/results_evaded.csv`；含 v1 的 333 条 + 新增 39 条 open_qa AI 文本，各 3 强度；规避集只有 AI 文本，AUROC 按 `figures/fig_heatmap.py` 约定并上基线 372 条人类样本计算）：

| 扰动强度 | 操作定义 | ppl_baseline / gltr_lite | openai | radar | mage | hc3 | fast_detect_gpt（自实现） | binoculars_lite（代理，不可解读） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 基线 | 无扰动 | 0.992 / 0.994 | 0.981 | 0.865 | 0.990 | 1.000 | 0.9935 | 0.600 |
| light | 2% 同形字替换 | 0.861 / **0.476** | **0.432** | 0.777 | 0.954 | 0.995 | 0.9415 | 0.851 |
| medium | 5% 同形字替换 | **0.530 / 0.344** | 0.499 | 0.638 | 0.836 | 0.974 | 0.8788 | 0.936 |
| heavy | 10% 同形字+零宽字符混合 | **0.038 / 0.131** | 0.465 | 0.279 | 0.443 | 0.523 | **0.7313** | 0.610 |

校准阈值下的 TPR 下降更剧烈（`data/results_evaded.csv`）：light 时 hc3 仍有 95.7%、fast_detect_gpt 50.5%、mage 46.5%，其余检测器已 ≤5.9%；medium 时 hc3 81.2%、fast_detect_gpt 30.6%、mage 5.1%，其余 ≈0；heavy 时 fast_detect_gpt 6.2%，其余全部 0%（binoculars_lite 代理除外）。

归因（按检测器原理分类）：
- **统计类（ppl_baseline / gltr_lite）最脆弱**：同形字（如拉丁 a→西里尔 а）改变 GPT-2 tokenizer 编码 → 生成稀有/异常 token → 对数概率崩塌 → 被判为「人类」，与 §1.1 的困惑度假设直接相关。gltr_lite 重拟合后输出的是饱和概率分数，light 即从 0.994 跌到 0.476（比 ppl_baseline 的 0.861 更脆）
- **openai（RoBERTa）在 light 就失效**（AUROC 0.432 跌破随机）：其分类高度依赖正常子词切分，2% 字符替换即把大量 token 打散，决策边界失效
- **hc3 与 mage 对轻/中度扰动显著更鲁棒**（medium 仍 0.97 / 0.84）：hc3 在同域 HC3 上微调、mage 在 27 个 LLM + 改写数据上训练，对异常 token 的模式更有容忍度；但 heavy（10% 混合零宽字符）下同样崩溃（0.52 / 0.44）
- **radar 偏弱**（0.78 → 0.64 → 0.28）；其校准阈值本就因小校准集而不稳（§1.1），扰动下 TPR 立即归零
- **fast_detect_gpt 是 heavy 扰动下排序最稳的检测器**（AUROC 0.731）：它的分数是跨全词表的条件分布均值/方差归一化量，同形字造成的个别异常 token 被词表平均稀释；但校准阈值针对原始文本分布，阈值下 TPR 仍降到 6.2%
- **binoculars_lite 代理的数值不可解读**：其分数本身方向分文体不一致，扰动后 AUROC 反而"升高"（0.60→0.94）是代理模型失效的表现，不是鲁棒性
- **结论修正**：分类器并非天然鲁棒——只是崩溃阈值从统计类的 2–5% 提高到了 5–10%；在 10% 混合扰动下，8 个检测器中 7 个的阈值下 TPR 归零（fast_detect_gpt AUROC 尚有 0.73、TPR 6.2%）

**两条关键限定**（写进伦理与研判结论）：
1. 该扰动对人类文本同样起作用——攻击者需处理整篇文本，且「人类文本被同样扰动后也会异常」意味着检测端可先做一致性检查；
2. 防御成本极低：零宽字符可被正则检出（`src/evaders/unicode_perturb.py` 的 zwsp_count 已验证），同形字可用 Unicode 规范化恢复。**这是「易被绕过但可低成本防御」的典型样本，不能得出「检测器无价值」的结论。**

> 注：`data/evaded_pairs.jsonl` 中规避文本的 `sim_method` 仍为 `fallback: difflib; exempt(structural)`（structural 扰动按构造语义不变、豁免相似度过滤；本机 .venv 已安装 sentence-transformers，等价写出类手段时可直接用 SBERT）。

### 1.4 水印混排攻击 [真实]

20 条 GPT-2 真实生成水印文本（z 均值约 11.8，全部检出）× 20 次随机混排试验 × 4 个水印占比（data/watermark_decay.csv，figures/out/fig_watermark_decay.png）：

| 水印内容占比 | TPR @ z=4 |
| --- | --- |
| 100%（原文） | 100% |
| 75% 混排 | 100% |
| 50% 混排 | 90% |
| 25% 混排 | **5%** |

- 误报基线：20 条人类文本 z ∈ [-2.03, 0.77]，z>4 误报 0/20——水印检测的统计特异性良好
- 与 [kirchenbauer2024reliability]「混排比改写更有效」结论方向一致（该文报告 25% 水印混排 200 token 时 AUC<0.7）
- 归因：混排直接稀释绿词密度，z 随 √T 与绿词占比双重衰减；改写类攻击则依赖 n-gram 泄漏，长文本下恢复更快

### 1.5 DetectGPT 自实现的冒烟结果：打分模型失配即反向 [真实/冒烟]

按 arXiv:2301.11305 Algorithm 1 在 `run_detector.py` 实现 `detectgpt_lite`（GPT-2 打分 + t5-small mask-filling 扰动，k=20，span=2 词；官方默认 k=100 + T5-large）。因 CPU 成本单条约 30 s，只做冒烟不做全量：

- **GPT-2 生成文本（白盒，打分模型=生成模型）**：3 条 GPT-2 水印文本 d = 4.71 / 3.25 / 2.73，均高于 HC3 人类文本的 d（1.44–2.84，均值 2.17）——曲率方向正确，实现与论文假设一致。
- **ChatGPT-3.5 文本（黑盒失配，GPT-2 给 ChatGPT 文本打分）**：5 条 AI 文本 d = 0.33–1.64（均值 0.83）**低于** 5 条人类文本（均值 2.17），10 条冒烟上方向完全反向（AUROC≈0.04）。
- 解释：DetectGPT 的假设是"生成文本位于其**源模型**对数概率曲面的局部极大值"。当打分模型与生成模型不是同一族时，人类文本在 GPT-2 下对 T5 扰动更敏感（log p 掉得更多）反而得到更大的 d。这与 Fast-DetectGPT 论文"黑盒设定下性能明显下降"的结论一致，也说明**零样本曲率检测器必须绑定与生成源接近的打分模型**；文献中 DetectGPT 黑盒 AUROC 0.7225 的数值不可由 GPT-2 打分直接复现。

## 2. 文献对照：改写类规避与各检测器弱点 [文献]

（完整数值表见 data/literature_benchmarks.md）

- **改写攻击**：DIPPER 使 DetectGPT 检出率 70.3%→4.6%（FPR=1%）[krishna2023dipper]；通用 paraphrase 随强度增加把各检测器 AUROC 拉向 0.5 [sadasivan2023paraphrasing]；对抗训练的 RADAR 也被自适应改写降低 TPR@1%FPR 达 64.49%（arXiv:2506.07001）
- **分布漂移**：RADAR、Wild、T5Sentinel、Fast-DetectGPT、PHD、LogRank、Binoculars 等 7 个检测器在未见域/模型下 TPR@1%FPR 部分场景低至 0% [tufts2024practical]（该文未评测 OpenAI RoBERTa）；Binoculars 官方承认非英文明显偏弱 [hans2024binoculars]；对抗改写（Adversarial Paraphrasing）使 RADAR / Fast-DetectGPT 的 TPR@1%FPR 分别降低 64.49% / 98.96% [cheng2025adversarial]
- **水印**：DIPPER/GPT-3.5 改写后 AUC 降 0.05–0.15，约 600 token 时恢复 >0.9 [kirchenbauer2024reliability]

## 3. 缺陷总表与绕过成本

| 缺陷类型 | 证据 | 影响的检测器类别 | 绕过/防御成本 |
| --- | --- | --- | --- |
| 误报：规整人类写作与短问答 | [真实] 8 个检测器在测试集 372 条人类文本中越阈 22 条（26 次），wiki_qa 11 + medicine_qa 4 + finance_qa 1 占 73%（另有 open_qa 4） | 全部（hc3 集中在 wiki/open_qa，radar 集中在 medicine/finance，统计类集中在 wiki/open_qa） | 检测端不可防御，只能靠流程层证据链 |
| 校准阈值不稳定 | [真实] 校准集仅 88 条人类，测试集 hc3/ppl/mage FPR 2.4%/1.1%/1.1% 超名义 1%；仅追加 5 对 open_qa 后 radar 阈值 0.9950→0.9988、测试 TPR 20.1%→1.3% | 全部 | 扩大校准集、按文体分层校准、同时报告 AUROC 与阈值 |
| 漏报：短文本 | [真实] open_qa（104 条）TPR openai 46.2% 最低；short(<700) 切片 TPR 普遍低于 long(>1000)（openai 36.7% vs 73.3%、ppl 51.0% vs 85.8%、gltr 63.3% vs 87.5%）；open_qa 人类回答偏短还使 ppl 误报 +2 | 分类器 + 统计类 | 加长文本可缓解；按长度分桶校准 |
| 漏报：更新模型分布漂移 | [文献] OOD TPR→0% [tufts2024practical]；[真实] HC3 分类器 0.9999 是域内（同分布）结果，不可外推 | 分类器类最严重 | 需持续再训练，永远滞后 |
| 绕过：改写 | [文献] DetectGPT 70.3→4.6%；对抗改写使 RADAR/Fast-DetectGPT TPR@1%FPR 降 64.49%/98.96% [krishna2023dipper][cheng2025adversarial] | 扰动类 > 分类器 > 统计类 | 低（公开工具即可） |
| 绕过：结构性扰动 | [真实] 2–10% 同形字：ppl 0.86→0.04、gltr 0.48→0.13、openai light 0.43、hc3/mage/fast_detect_gpt 5–10% 才崩；heavy 时阈值下 TPR 仅 fast_detect_gpt 6.2%，其余 0% | 统计类最脆弱；分类器/曲率类阈值更高但仍失效 | 极低，但防御成本也极低（规范化+正则） |
| 绕过：水印混排 | [真实] 25% 占比 TPR→5% | 水印类 | 低（复制粘贴即可） |
| 代理模型失效 | [真实] binoculars_lite（gpt2/distilgpt2）AUROC 0.60，eli5/open_qa 上方向相反，扰动下数值不可解读 | 仅代理实现 | 需 GPU 跑官方 Falcon-7B 对 |

## 4. 证据索引（G4-3）

- 真实实验数据：data/results_basic.csv（744×8 = 5952 行）、data/results_calibration.csv（176×8 = 1408 行）、data/metrics.csv（88 行）、data/results_evaded.csv（1116×8 = 8928 行）、data/false_positive_cases.csv（22 条越阈人类文本）、data/watermark_samples.jsonl（20 条）、data/watermark_decay.csv
- 真实图表：figures/out/fig_roc.png、fig_scores.png、fig_metrics.png、fig_heatmap.png、fig_evade_bar.png、fig_watermark_decay.png
- 文献数值：data/literature_benchmarks.md（逐条标注出处）
- 局限声明：真实实验文本为 ChatGPT-3.5 时代文本（HC3 样本库 920 条，含为补足 G1-1 而放宽长度下限追加的 44 对 open_qa），AUROC 数值不可外推到 GPT-4 时代；8 个检测器（ppl_baseline、gltr_lite、openai、hc3、radar、mage、自实现 fast_detect_gpt、binoculars_lite 代理）已在本机 CPU 真实运行，但官方 Binoculars（Falcon-7B 对，需 GPU）、官方 Fast-DetectGPT 原实现（更大模型对）、官方 DetectGPT（仅 lite 版冒烟）、SynthID-Text 未复现，其表现引用文献公开数据；binoculars_lite 为 gpt2/distilgpt2 代理对，不能代表官方 Binoculars


> （注：文档部分内容可能由 AI 生成）