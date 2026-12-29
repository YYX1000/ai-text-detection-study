# 零样本 AI 文本检测器 S0 调研报告：GLTR / DetectGPT / Fast-DetectGPT / Binoculars

## 研究概述

本报告聚焦 4 个**无需训练**的零样本 AI 文本检测器，逐项梳理论文信息、核心假设、输入要求、输出形式、计算开销、开源仓库、已知局限与本地最小运行条件。所有论文信息与 AUROC 数据均抓取自 arXiv 官方页面或官方 GitHub README；paraphrase 衰减数据来自 NeurIPS 2023 论文（Krishna et al.）的官方摘要。凡属工程经验推断（未见于官方文档）的内容均已标注「推断」。

---

## 1. GLTR

### 论文信息
- 标题：*GLTR: Statistical Detection and Visualization of Generated Text*
- 作者：Sebastian Gehrmann（Harvard SEAS）、Hendrik Strobelt（IBM Research / MIT-IBM Watson AI Lab）、Alexander M. Rush（Harvard SEAS）
- 年份：2019，ACL 2019 Demo Track
- arXiv：https://arxiv.org/abs/1906.04043（来源：arXiv abs 页与 HTML 全文，已抓取）

### 核心假设
机器生成系统为保证流畅，倾向于从模型分布的「头部」采样（top-k / beam / 低温采样），因此生成的词大多是检测模型的高概率、高排名词；人类则更频繁使用分布尾部（低排名）的词，即使上下文熵很低也如此。GLTR 赌的是**词级排名分布的偏移**，不是单一的困惑度分数。

### 输入要求
- 需要一个「检测模型」的完整权重访问（官方部署版用 GPT-2 117M 与 BERT）：需要能计算每个 token 的条件概率与全词表排名。
- 白盒场景可用源模型本身；黑盒场景可用同类型的替代 LM。不需要源模型 API 的对数概率接口，本地有权重即可。

### 输出形式
- **可视化为主**：逐 token 的 top-k 着色叠加（top-10 绿 / top-100 黄 / top-1000 红 / 其余紫），加三张直方图（top-k 桶分布、概率分布、熵分布），以及悬停显示 top-5 预测与排名。
- 论文中的自动分类实验用「top-k 桶分布」作为特征训练 logistic 回归，得到单一统计量；但工具本身不输出单一分数。

### 计算开销
- GPT-2 117M / BERT-base 级别模型，~110M–340M 参数（~0.5–1.4 GB 权重）；对每个 token 做一次前向（BERT 需逐 token mask，开销更大）。CPU 完全可跑。

### 开源实现
- 官方仓库：https://github.com/HendrikStrobelt/detecting-fake-text（来源：arXiv 1906.04043 HTML 全文中给出的链接）
- 在线 demo：http://gltr.io（来源：同上；本次抓取该域名时出现 SSL 证书错误，demo 可用性需自行验证）

### 已知局限
- 原论文实验（GPT-2 1.5B 时代）：top-k 特征 + logistic 回归 AUC 0.87（GPT-2 检测模型）/ 0.85（BERT）；纯平均概率仅 0.71（来源：论文 Table 1）。
- 明确以「人机协作」为定位：人工研究显示人类判别率从 54% 提升到 72%，并非自动检测器。
- 论文自述局限：核心假设依赖「生成使用有偏采样」；从尾部强行采样可规避（但牺牲连贯性）；对条件在隐藏 seed 上的生成样本效果存疑。
- 针对现代 LLM（高熵、指令微调后采样更自然）效果会显著衰减——此为后续文献共识（推断，非原论文数据）。短文本下 top-k 桶统计噪声大，效果下降（推断）。

### 本地最小运行条件
- ✅ **可**：GPT-2 117M + CPU 即可完整跑通本地版（原设计即是这个量级）。仓库年代较早（2019），依赖（旧版 PyTorch / pytorch-pretrained-bert）需要降级或小幅改代码（推断：README 未测试新版环境）。

---

## 2. DetectGPT

### 论文信息
- 标题：*DetectGPT: Zero-Shot Machine-Generated Text Detection using Probability Curvature*
- 作者：Eric Mitchell、Yoonho Lee、Alexander Khazatsky、Christopher D. Manning、Chelsea Finn（Stanford）
- 年份：2023，ICML 2023
- arXiv：https://arxiv.org/abs/2301.11305（已抓取，Comments 标注 ICML 2023）

### 核心假设
由 LLM 采样的文本倾向于落在该模型对数概率函数的**负曲率（局部极大值）区域**：即模型自己生成的文本的 log probability 明显高于对其做小扰动后的版本。赌的是「概率曲率」——生成文本处于概率面的峰值上，对扰动敏感。

### 输入要求
- 需要（白盒）源模型的 log probability，或（黑盒）一个可替代的小型 LM 的 log probability；
- 另需一个通用填充式 LM（原文用 T5）做小扰动（fill-in mask 改写）。
- 无需训练、无需收集正负样本。

### 输出形式
- 单一标量分数 d(x)：原文 log prob 与 T 次扰动样本平均 log prob 之差，超过阈值判为生成。

### 计算开销
- 需要 T（默认 ~100）次扰动：每次扰动 = 1 次 T5 前向生成 + 1 次打分模型前向，再加原文 1 次前向；单条文本约 200+ 次模型前向。
- 论文实验含 GPT-NeoX 20B 源模型（~40 GB+ 权重），但检测时可用 GPT-2 级打分模型；主要成本在 T 次扰动采样，GPU 上也是四者中最慢（Fast-DetectGPT 论文测得比其慢 340 倍）。

### 开源实现
- 官方仓库：https://github.com/eric-mitchell/detect-gpt（已抓取，README 自称 "Official implementation"）
- 项目页 / demo：https://detectgpt.ericmitchell.ai/ 与 https://ericmitchell.ai/detectgpt（来源：arXiv 摘要内链接）

### 已知局限
- 摘要报告：GPT-NeoX 生成假新闻检测从最强零样本基线 0.81 AUROC 提升至 0.95（来源：arXiv 摘要）。
- **Paraphrase 攻击严重衰减**：DIPPER（11B paraphrase 模型）将 DetectGPT 检测准确率从 70.3% 降至 4.6%（FPR 固定 1%），且同样击穿 GPTZero、OpenAI classifier 与水印方案（来源：Krishna et al., *Paraphrasing evades detectors of AI-generated text, but retrieval is an effective defense*, NeurIPS 2023, arXiv 2303.13408 摘要）。
- 黑盒场景（检测 ChatGPT/GPT-4 文本、用替代小模型打分）性能明显下降——Fast-DetectGPT 论文测得 DetectGPT 对 ChatGPT/GPT-4 文本仅 0.7225 AUROC（来源：Fast-DetectGPT 官方 README 对比表）。
- 短文本：曲率估计依赖扰动平均，短文本统计量方差大、效果下降（推断，非论文原文数据）。低资源语言：论文仅做英语，依赖的 T5 扰动在其他语言上质量弱（推断）。

### 本地最小运行条件
- ✅ **可**：用 GPT-2（124M）做打分模型 + t5-small/base 做扰动，在 CPU 上跑通 demo 完全可行，只是 T 次扰动使 CPU 推理慢（分钟级/条，推断）。仓库 requirements 即基于 transformers 生态。

---

## 3. Fast-DetectGPT

### 论文信息
- 标题：*Fast-DetectGPT: Efficient Zero-Shot Detection of Machine-Generated Text via Conditional Probability Curvature*
- 作者：Guangsheng Bao、Yanbin Zhao、Zhiyang Teng、Linyi Yang、Yue Zhang（西湖大学等）
- 年份：2023（arXiv 提交）/ 2024，ICLR 2024
- arXiv：https://arxiv.org/abs/2310.05130（已抓取，Comments 标注 ICLR 2024 camera version）
- OpenReview：https://openreview.net/forum?id=Bpcgcr8E8Z（来源：官方 README）

### 核心假设
将 DetectGPT 的「扰动 + 曲率」改述为**条件概率曲率**：用采样模型在原文条件下的下一个 token 分布取代 T 次显式扰动，通过条件期望曲率（instrumental distribution 与打分模型条件分布的交叉差异）区分机器与人的选词习惯。赌的是「LLM 与人类在同一上下文下的词选择分布存在系统性差异」，无需扰动即可估计曲率。

### 输入要求
- 需要两个模型的本地权重：**采样模型**（提供条件分布，建议 instruct 版本）+ **打分模型**（默认同族 base 模型），均需输出对数概率。
- 黑盒场景用替代模型对（如 falcon-7b / falcon-7b-instruct，README 新增推荐 llama3-8b / llama3-8b-instruct）；亦可通过 Glimpse 项目用 GPT-3.5 等闭源 API 做打分（来源：官方 README）。

### 输出形式
- 单一标量 criterion（如 demo 输出 "Fast-DetectGPT criterion is 1.9299, 82% probability machine-generated"），并给出机器生成概率；非可视化。

### 计算开销
- 单条文本只需 2 个模型各 1 次前向（若干 token 采样 + 打分），**340× 快于 DetectGPT**（Tesla A100 实测，来源：官方 README）。
- 默认模型 gpt-neo-2.7B（~5.5 GB）；推荐 falcon-7b / llama3-8B（~14–16 GB fp16，需 GPU）。README 实验环境：1×A100 80GB。

### 开源实现
- 官方仓库：https://github.com/baoguangsheng/fast-detect-gpt（已抓取，README 含本地 demo、实验脚本、GPT-3/ChatGPT/GPT-4 生成数据）
- 在线 demo：https://fastdetect.net（来源：README）

### 已知局限
- 性能数据（官方 README 表）：5 模型白盒平均 AUROC 0.9887（DetectGPT 0.9554）；**黑盒（ChatGPT/GPT-4 文本）0.9338，相对 DetectGPT（0.7225）提升约 76%**。
- 论文本身报告对 paraphrase 攻击的鲁棒性显著优于 DetectGPT，但 paraphrase 后 AUROC 仍有明显下降（论文正文有具体数字，本次仅核实摘要与 README，未逐一抽取正文表格——引用前建议查论文 Table）。
- 对短文本：依赖整段文本的条件曲率统计，短文本信号弱（推断）。
- 低资源语言：方法依赖的采样/打分模型对需覆盖该语言；falcon/llama3 均以英文语料为主（推断；对比 Binoculars 官方明确承认此局限）。

### 本地最小运行条件
- ✅ **可（有妥协）**：本地 demo `python scripts/local_infer.py` 默认 gpt-neo-2.7B（~11 GB fp32 / ~5.5 GB fp16）。CPU 上可跑通但每条文本需分钟级（推断）；若换成 GPT-2 级小模型（代码支持传 `--sampling_model_name`）可 CPU 流畅跑通 demo，但论文级精度依赖 2.7B–8B 模型对。

---

## 4. Binoculars

### 论文信息
- 标题：*Spotting LLMs With Binoculars: Zero-Shot Detection of Machine-Generated Text*
- 作者：Abhimanyu Hans、Avi Schwarzschild、Valeriia Cherepanova、Hamid Kazemi、Aniruddha Saha、Micah Goldblum、Jonas Geiping、Tom Goldstein（UMD 等）
- 年份：2024，ICML 2024（arXiv 页未直接标注会议名，arXiv:2401.12070，v3 2024-10）
- arXiv：https://arxiv.org/abs/2401.12070（已抓取）

### 核心假设
解码器 LLM 预训练数据高度重叠（Common Crawl、Pile 等），因此机器生成文本在**两个近缘模型之间的交叉困惑度「交叉感知」稳定且偏低**，而人类文本使两模型的分歧更大。赌的是「任意两个足够相似的 LLM 看待彼此生成的文本都异常一致」——即交叉困惑度与自身困惑度之比。

### 输入要求
- 需要两个本地预训练 LM 权重：默认 **Falcon-7B（observer）+ Falcon-7B-Instruct（performer）**（来源：官方 README）。
- 不需要源模型、不需要源模型对数概率、完全模型无关（对未见过的新 LLM 也有效）。

### 输出形式
- 单一标量分数（`compute_score`，示例 0.7566）+ 固定全局阈值二分类（`predict`，如 "Most likely AI-Generated"）。阈值基于 Falcon 对训练数据选定（来源：README）。

### 计算开销
- 两个 7B 模型，共 ~14B 参数：fp16 约 28 GB 显存，fp32 约 56 GB——**实际需要 GPU**（单张 A100/多张消费级卡；fp16 下限约 30GB 级显存，推断）。
- 单条文本只需两个模型各一次前向，无扰动、无采样，推理成本低（推断：机制与 Fast-DetectGPT 同级，远低于 DetectGPT）。

### 开源实现
- 官方仓库：https://github.com/ahans30/Binoculars（已抓取，pip 可安装 `pip install -e .`，Python 3.9）
- 在线 demo（HF Space）：https://huggingface.co/spaces/tomg-group-umd/Binoculars（来源：README）

### 已知局限
- 官方 README「Limitations」**明确承认：对英文以外的语言检测能力明显较弱**（原文："more proficient in detecting English language text compared to other languages"）。
- 摘要报告：广泛文档类型上以 0.01% FPR 检出超过 90% 的 ChatGPT 及其他 LLM 生成样本（无训练数据）。
- 对 paraphrase：论文正文显示较鲁棒（其高频卖点之一），但强度取决于 paraphrase 程度（未在本次抓取的摘要/README 中给出具体 AUROC 表，引用具体数字需查正文）。
- 短文本：分数是全文聚合，越短区分度越低（推断）。

### 本地最小运行条件
- ❌ **难以只用 GPT-2 级模型**：代码允许换打分模型对，理论上可传 GPT-2 两个变体跑通接口，但全局阈值基于 Falcon-7B 对标定，小模型对效果会崩（推断）。7B×2 的显存需求使 CPU demo 不现实（fp16 下 ~28 GB，速度上也极慢）。四者中本地门槛最高的一个。

---

## 横向对比（关键要点）

| 维度 | GLTR | DetectGPT | Fast-DetectGPT | Binoculars |
|---|---|---|---|---|
| 会议/年份 | ACL Demo 2019 | ICML 2023 | ICLR 2024 | ICML 2024（arXiv:2401.12070） |
| 核心假设 | 词级 top-k 排名偏移 | 概率曲率（扰动敏感） | 条件概率曲率（无扰动） | 交叉感知（双模型交叉困惑度） |
| 模型访问 | 1 个 LM 权重 | 源/替代 LM logprob + T5 扰动器 | 2 个 LM（sampling+scoring） | 2 个近缘 LM（7B 对） |
| 输出 | 可视化（token 着色+直方图） | 单一分数 | 单一分数+概率 | 单一分数+固定阈值 |
| 单条成本 | 1 次前向 | ~T（100）次扰动前向 | ~2 次前向（340× 快于 DetectGPT） | 2 次前向 |
| CPU + GPT-2 级可行 | ✅（原生设计） | ✅（慢，分钟级） | ✅（换小模型可跑） | ❌（需 7B×2） |
| 仓库 | HendrikStrobelt/detecting-fake-text | eric-mitchell/detect-gpt | baoguangsheng/fast-detect-gpt | ahans30/Binoculars |

## 信息缺口与注意事项

1. Fast-DetectGPT 与 Binoculars 在 paraphrase / 短文本 / 低资源语言上的**具体 AUROC 数字**分布在论文正文表格中，本次核实了摘要与 README 级数据；引用精确数字前需打开 PDF（arXiv 2310.05130v3、2401.12070v3）逐表核对。
2. Binoculars 的会议信息：arXiv 页未标注 ICML，需以正式发表记录（ICML 2024）复核（推断，标注为待确认）。
3. gltr.io 在线 demo 抓取时出现 SSL 证书错误，在线服务可用性未验证；本地仓库是可靠路径。
4. GLTR 仓库为 2019 年代码，环境（旧版 PyTorch）在新机器上需自行适配（推断）。


> （注：文档部分内容可能由 AI 生成）