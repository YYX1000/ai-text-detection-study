# 基于分类器的 AI 文本检测器专项调研（S0）

## 研究概述

本报告针对 S0 调研阶段的「分类器（fine-tuned supervised classifier）路线」，核实了 4 个主流开源检测器的论文出处、原理、输入输出、模型规模、开源地址、已知局限与本地跑通条件。所有 URL 均经网络抓取核实（截至本调研执行时），未收录未经核实的链接。重点覆盖：OpenAI GPT-2 输出检测器、Hello-SimpleAI HC3 RoBERTa 检测器、RADAR 对抗训练检测器，并补充 MAGE（Longformer 分类器）作为第 4 个。

---

## 1. OpenAI GPT-2 Output Detector（RoBERTa fine-tune）

### 论文/来源
- **论文**：Solaiman et al., "Release Strategies and the Social Impacts of Language Models", arXiv:1908.09203（v1 提交 2019-08-24，v2 2019-11-13），OpenAI 报告（71 页）。
  - 已核实页面：https://arxiv.org/abs/1908.09203
- **作者**：Irene Solaiman, Miles Brundage, Jack Clark 等（OpenAI）。

### 核心原理
- **二分类器**：在 RoBERTa（base/large）上 fine-tune，训练数据为人类文本（WebText）与 **GPT-2 生成的文本**的配对样本；论文中的检测器在 250k WebText + 250k GPT-2（最大 1.5B）生成样本上训练（数据规模以论文正文为准，此处标注为本报告记忆性描述，建议以原文第 5 节复核）。
- 关键点：训练/测试混合来自 GPT-2 家族，因此本质上是对「GPT-2 vs 人」这一分布对建模。

### 输入要求与输出形式
- 输入：单段英文文本（Web 界面推荐至少 50 token，效果随文本长度增强）。
- 输出：`real` / `fake` 两个标签及概率（softmax 概率）。

### 模型大小与推理开销
- **roberta-base** 版本：约 125M 参数，权重约 500 MB（fp32）；**roberta-large** 版本约 355M 参数，约 1.4 GB。
- 均为纯 encoder 分类器，**CPU 推理完全可行**（单条文本毫秒~秒级），无需 GPU。

### 开源地址（已核实）
- 原始 GitHub 仓库 `openai/gpt-2-output-detector` **本次抓取返回 404，疑似已被删除/下线**（https://github.com/openai/gpt-2-output-detector → 404）。
- **HuggingFace 官方镜像（可用）**：
  - https://huggingface.co/openai-community/roberta-base-openai-detector （text-classification，MIT，下载约 15 万/月，likes 137）
  - https://huggingface.co/openai-community/roberta-large-openai-detector
  - （均已通过 HF API `search=openai-detector` 核实，引用 arXiv:1908.09203；社区另有 onnx-community 的 ONNX 量化版可直接在浏览器/边缘端跑。）

### 已知局限
- **分布漂移严重**：训练目标是 GPT-2 生成文本。对 GPT-3、GPT-3.5/4、Claude 等更新模型生成质量更高、更接近人写的文本，检测效果显著退化（定性结论，依据 Sadasivan et al. 2023 等）；注意 arXiv:2412.05139 [tufts2024practical] 实际评测的是 RADAR、Binoculars、Fast-DetectGPT 等 7 个检测器（**不含 OpenAI RoBERTa**），其「TPR@1%FPR 最低 0%」不应记在 OpenAI RoBERTa 名下。
- **被改写绕过**：Sadasivan et al.（arXiv:2303.13408）证明 DIPPER 等改写器可显著降低该类检测器召回。

### 本地跑通最小条件
- `pip install transformers torch`；`AutoModelForSequenceClassification.from_pretrained("openai-community/roberta-base-openai-detector")` + 对应 tokenizer；CPU 即可，内存约 1 GB。

---

## 2. Hello-SimpleAI / HC3 RoBERTa 检测器

### 论文/来源
- **论文**：Guo et al., "How Close is ChatGPT to Human Experts? Comparison Corpus, Evaluation, and Detection"（HC3），arXiv:2301.07597，2023-01-18。
  - 已核实页面：https://arxiv.org/abs/2301.07597
- **作者**：Biyang Guo 等。

### 核心原理
- 基于 **HC3 数据集**（Human ChatGPT Comparison Corpus：数万条人类专家与 ChatGPT 对同一问题的回答，覆盖 open-domain/金融/医疗/法律/心理）。
- **二分类器**：在 `roberta-base` 上以 HC3 全量数据（含整段回答与切分句子的混合）fine-tune **1 epoch**（model card 原文确认，与论文实验一致）。论文中还构建了另外两种检测系统（如 LSTM / BERT 变体），HF 上开源的主推 RoBERTa 版。
- 同系列还有 `chatgpt-detector-roberta-chinese`（中文版）、`chatgpt-detector-qa` 等。

### 输入要求与输出形式
- 输入：英文（或中文版对应中文）单段文本，tokenize 时 `truncation=True, max_length=512`。
- 输出：`ChatGPT` / `Human` 二分类标签 + softmax 概率。

### 模型大小与推理开销
- roberta-base 规格：约 125M 参数、约 500 MB；**CPU 推理可行**。
- HF 页面显示月下载约 13 万次，社区生态成熟（100+ Spaces 直接调用）。

### 开源地址（已核实）
- 模型：https://huggingface.co/Hello-SimpleAI/chatgpt-detector-roberta （model card 已抓取核实）
- 数据集：https://huggingface.co/datasets/Hello-SimpleAI/HC3
- 代码/项目：https://github.com/Hello-SimpleAI/chatgpt-comparison-detection （arXiv 摘要与 model card 均给出此链接）
- 中文版：https://huggingface.co/Hello-SimpleAI/chatgpt-detector-roberta-chinese （model card/项目页列出，属同一项目家族）

### 已知局限
- **训练分布 = ChatGPT(gpt-3.5) 的问答式回答**：对非问答体裁（新闻、学术长文）以及对 GPT-4/Claude 等更强模型的输出存在漂移；HC3 论文自评其在跨场景下性能下降。
- 1 epoch、约 2.4 万 QA 对的训练量偏小，易过拟合 ChatGPT 的行文风格（如「首先/总之」结构化措辞），对人工模仿或轻度改写敏感。
- 被改写绕过：RADAR、MAGE 等论文均把它作为 baseline，改写（DIPPER/GPT-3.5 paraphrase）后召回大幅下降。

### 本地跑通最小条件
- `pip install transformers torch`，加载上述 HF checkpoint，CPU 即可（约 1 GB 内存）。中文版需配套中文 tokenizer。

---

## 3. RADAR（对抗训练的鲁棒 AI 文本检测器）

### 论文/来源
- **论文**：Xiaomeng Hu, Pin-Yu Chen, Tsung-Yi Ho, "RADAR: Robust AI-Text Detection via Adversarial Learning", **NeurIPS 2023**（任务描述中的"2024"有误，实际为 NeurIPS 2023）。
  - arXiv（已核实）：https://arxiv.org/abs/2307.03838
  - NeurIPS 正式版 PDF：https://proceedings.neurips.cc/paper_files/paper/2023/file/30e15e5941ae0cdab7ef58cc8d59a4ca-Paper-Conference.pdf
- **作者**：IBM Research（IBM-Labs）团队。

### 核心原理
- **不是单纯二分类，而是「paraphraser + detector」对抗联合训练**：用一个 paraphraser（改写器）以逃避检测为目标改写 AI 文本，detector（**roberta-large** fine-tune）以识破改写为目标，二者交替对抗更新（类似 GAN 式 min-max）。
- 训练/评测覆盖 8 个 LLM（Pythia、Dolly 2.0、Palmyra、Camel、GPT-J、Dolly 1.0、LLaMA、Vicuna）与 4 个数据集；论文报告对未见 LLM 有较强迁移性，并用 GPT-3.5-Turbo 验证。
- 输出形式：单头输出「AI 生成概率」（GitHub README 示例：`F.log_softmax(...)[,0].exp()`，max_length=512）。

### 输入要求与输出形式
- 输入：英文单段文本，`truncation=True, max_length=512`。
- 输出：AI-generated 概率（0~1 标量）。

### 模型大小与推理开销
- detector 本体为 roberta-large（约 355M 参数，约 1.4 GB）；**推理仅需 detector，CPU 可跑**（比 base 慢但可行）。
- 注意：训练时需 paraphraser + 生成 LLM + GPU，**复现训练成本高**；仅推理门槛低。
- HF 上按目标模型发布了多个 checkpoint，如 `TrustSafeAI/RADAR-Vicuna-7B`（GitHub README 代码确认使用该模型名，org 为 TrustSafeAI；README 同时给出 demo https://radar.vizhub.ai/）。

### 开源地址（已核实）
- 代码（GitHub README 已抓取）：https://github.com/IBM-Labs/RADAR
  - NeurIPS 2023 论文、RADAR demo、conda env（`env/radar_core.yaml`）、`radar_examples.ipynb` 均在 README 中给出。
- HuggingFace 权重：`TrustSafeAI/RADAR-Vicuna-7B`（经 IBM-Labs README 代码示例核实；HF API 直查该路径返回鉴权异常，建议以 README 为准本地 `from_pretrained` 验证下载）。
- 在线 demo：https://radar.vizhub.ai/

### 已知局限
- 对**未见过的改写手段**仍可被绕过：NeurIPS 2025 "Adversarial Paraphrasing"（arXiv:2506.07001，已核实）报告以 OpenAI-RoBERTa-Large 为引导的对抗改写可将 RADAR 的 TPR@1%FPR 降低 64.49%。
- "A Practical Examination of AI-Generated Text Detectors"（[tufts2024practical]，arXiv:2412.05139，已核实作者/摘要）在未见领域/未见模型上实测 RADAR、Wild、T5Sentinel、Fast-DetectGPT、PHD、LogRank、Binoculars 共 7 个检测器，部分场景 TPR@1%FPR 最低为 0%（不含 OpenAI RoBERTa）；ARB 基准（arXiv:2607.29539）报告 RADAR 在「LLM 改写人类文本」场景召回从 66.8% 跌至 12.2%；Adversarial Paraphrasing（[cheng2025adversarial]，arXiv:2506.07001）使 RADAR / Fast-DetectGPT 的 TPR@1%FPR 分别降 64.49% / 98.96%。
- 官方 README 亦演示了用 gpt-3.5-turbo/gpt-4 paraphrase 攻击检测器的流程（说明团队自认改写是核心威胁）。

### 本地跑通最小条件
- `conda env create -f env/radar_core.yaml` + `pip install -r env/radar_requirements.txt`；加载 `TrustSafeAI/RADAR-Vicuna-7B`；CPU 可推理（约 2 GB 内存），GPU 非必需。

---

## 4. 补充：MAGE（Longformer 分类器）

### 论文/来源
- **论文**：Li et al., "MAGE: Machine-generated Text Detection in the Wild", **ACL 2024**（长文），arXiv:2305.13242。
  - 已核实页面：https://arxiv.org/abs/2305.13242 ；ACL Anthology：https://aclanthology.org/2024.acl-long.3
- **作者**：Yafu Li 等（浙大、西湖大学、HKU、腾讯 AI Lab）。

### 核心原理
- **面向"in the wild"场景的二分类器**：训练集刻意混合 10 个领域的人类文本与 **27 个主流 LLM**（7 个来源：OpenAI、LLaMA、EleutherAI 等）的生成文本，共约 447,674 条，训练 Longformer 分类器。
- 设计目标是显式对抗分布漂移（多模型、多领域混合训练），论文报告 top 检测器对 OOD 新模型（GPT-4）文本可识别 86.54%。

### 输入要求与输出形式
- 输入：长文本（Longformer 支持 4096 token，适合文章级输入）；官方建议按其预处理脚本清洗文本。
- 输出：`machine(0) / human(1)` 二分类标签 + 概率（HF 数据集/模型约定：label 0 = machine, 1 = human）。

### 模型大小与推理开销
- Longformer-base 规格（约 149M 参数）；**CPU 推理可行**，长序列（4096）下 CPU 延迟明显高于 RoBERTa，批处理建议 GPU。

### 开源地址（已核实）
- 模型：https://huggingface.co/yaful/MAGE （HF API 核实：longformer, text-classification, Apache-2.0, 月下载约 2300+）
- 数据集：https://huggingface.co/datasets/yaful/MAGE
- 代码：https://github.com/yafuly/MAGE （含 Google Drive/腾讯微云下载、testbed 构建脚本）
- 在线 demo：https://detect.westlake.edu.cn/

### 已知局限
- 官方自建「wilder」测试集显示：GPT-4 生成 + gpt-3.5 paraphrase 后性能显著下降；DEPO（arXiv:2607.29539 所引）与 arXiv:2506.07001 等后续攻击论文均将 MAGE 作为靶子并成功大幅降低其检出率。
- 对 2024 年之后的新模型（GPT-4o、Claude 3+ 等）无训练数据，泛化仍靠风格共性。

### 本地跑通最小条件
- `pip install transformers datasets clean-text`（即仓库 requirements）；加载 `yaful/MAGE`；CPU 可跑，长文输入建议 ≤ 4096 token。

---

## 关键要点（横向对比）

| 检测器 | 底座 | 参数量 | CPU 推理 | 训练分布 | 抗改写设计 | 主要死穴 |
| --- | --- | --- | --- | --- | --- | --- |
| OpenAI detector (2019) | RoBERTa base/large | 125M/355M | ✅ | GPT-2 vs WebText | 无 | 对新模型漂移最严重 |
| HC3 detector (2023) | RoBERTa base | 125M | ✅ | ChatGPT vs 人类 QA | 无 | 问答体裁绑定、易过拟合 |
| RADAR (NeurIPS'23) | RoBERTa large | 355M | ✅ | 多 LLM + 对抗改写 | 对抗训练 | 仍被自适应改写（降 TPR@1%FPR 约 64%） |
| MAGE (ACL'24) | Longformer | ~149M | ✅（长文慢） | 10 域 × 27 LLM 混合 | 多模型混合训练 | paraphrase 后召回大幅下降 |

- 四者均为**监督二分类**路线，推理端开销均低、CPU 可跑；训练端成本差异大（RADAR 需 GPU + paraphraser 联训）。
- **共同模式**：训练分布内表现好，但对未见生成模型与改写攻击普遍退化；RADAR 与 MAGE 分别用「对抗训练」和「野化数据混合」缓解，但仍非免疫。
- OpenAI 原始 GitHub 仓库已 404，**本地复现应改用 HF `openai-community/*` 镜像**，这一点对 S0 冒烟测试的取数路径有直接影响。

## 额外考虑

- 原 GitHub `openai/gpt-2-output-detector` 的 404 未经官方公告佐证，可能是暂时性下线；报告中已标注访问时间点。
- `TrustSafeAI/RADAR-Vicuna-7B` 的 HF API 元数据查询返回鉴权异常（工具端现象），但模型名与用法经 IBM-Labs 官方 README 核实；建议 G0 冒烟测试时以 `from_pretrained` 实际拉取验证。
- 本报告未评测未提供权重的检测器（如 OpenAI 2023 AI Text Classifier 已下线、Ghostbuster/Binoculars 属任务排除范围或非分类器路线）。
- 被改写绕过的量化数据引自后续攻击/评测论文（arXiv:2506.07001、2412.05139、2607.29539），均为已核实存在的 arXiv 页面（2412.05139 与 2506.07001 的作者/标题/摘要已通过 arXiv API 核对，并已收入 references.bib）；具体数字以对应论文正文为准，本报告引用其摘要中的自述数字。


> （注：文档部分内容可能由 AI 生成）