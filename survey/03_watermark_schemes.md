# LLM 文本水印代表方案调研：Kirchenbauer 2023 与 SynthID-Text（含文献元数据核实）

## 研究概述

本报告聚焦两个 LLM 文本水印代表方案：Kirchenbauer et al. 2023（绿/红词表哈希水印）与 Google DeepMind 的 SynthID-Text（Nature 2024，Tournament 采样水印）。基于 arXiv 官方页面、GitHub 官方仓库 README、Nature 论文引用信息及多家媒体报道交叉核实，给出方案原理、检测端依赖关系、改写攻击鲁棒性、开源实现与本地复现条件，并核实 SynthID-Text 与 Fast-DetectGPT 两条文献的元数据。

**关键结论速览**：两个水印方案均属「生成端嵌入」型，检测端只需密钥和 tokenizer 级哈希逻辑、无需访问模型参数，但**都无法对第三方黑盒模型生成（未加水印）的文本做事后检测**——即实验中只能是「复现水印」而非对任意黑盒文本检测。两条文献核实结果：SynthID-Text 元数据基本正确（仅可补充卷期页码）；Fast-DetectGPT 的发表处是 **ICLR 2024**（不是 ICML 2023），作者列表正确。

---

## 一、Kirchenbauer et al. 2023「A Watermark for Large Language Models」

### 1.1 元数据（已核实，来源：arXiv 2301.10226 页面）

- **标题**：A Watermark for Large Language Models
- **作者**：John Kirchenbauer*, Jonas Geiping*, Yuxin Wen, Jonathan Katz, Ian Miers, Tom Goldstein（*共同一作；University of Maryland）
- **年份**：2023（arXiv v1 2023-01-24；v4 2024-05-01）
- **发表处**：**ICML 2023**（arXiv Comments 明确 "Published at ICML 2023"）
- **arXiv**：2301.10226
- 建议 bibtex：

```bibtex
@inproceedings{kirchenbauer2023watermark,
  title     = {A Watermark for Large Language Models},
  author    = {Kirchenbauer, John and Geiping, Jonas and Wen, Yuxin and Katz, Jonathan and Miers, Ian and Goldstein, Tom},
  booktitle = {International Conference on Machine Learning (ICML)},
  year      = {2023}
}
```

### 1.2 水印嵌入与检测原理

**生成端**：在每个生成步 t，用前文 token（上下文宽度 h，原论文 h=1，即前一个 token）作为随机种子，经 PRNG/哈希把词表随机划分为「绿表」G_t（比例 γ）与「红表」。采样前对 logits 加偏置：绿表 token 的 logit 加 δ（软水印），再 softmax 采样。原论文推荐参数 γ=0.25、δ=2.0。

**检测端**：只需密钥（hash 种子/盐值）和 tokenizer，重算每个位置的绿表，统计文本中落入绿表的 token 数 |s|，计算 z 分数：

z = (|s| − γT) / √(γ(1−γ)T)

z 超过阈值（如 4）即判定为机器生成，p 值可解释。**无需访问模型 API 或参数**（arXiv 摘要原文明确说明）。

### 1.3 检测端是否需要生成端配合 / 能否事后检测黑盒文本

- **需要配合**：水印必须在生成时由采样程序嵌入；检测端只依赖密钥与哈希规则，**不依赖模型权重**。
- **不能**对第三方黑盒模型生成、且未加水印的文本做事后检测——水印不存在于其中。因此实验定位是「复现水印」：用开源模型（如 OPT/Llama）自建水印生成与检测管线，验证论文结论（检出率、质量损失、攻击鲁棒性）；不能用于检测 GPT-4 等未加水印黑盒模型的输出。
- 同组后续论文（Kirchenbauer et al., On the Reliability of Watermarks for LLMs, **ICLR 2024**, arXiv 2306.04634）指出：简单 h=1 LeftHash 方案的绿表规则可被第三方通过统计低概率词逆向推出，保密部署应使用 SelfHash（h=4 + min-PRF）等更安全变体。

### 1.4 改写 / paraphrase 攻击鲁棒性

原 ICML 2023 论文结论为「无攻击场景下极强检测」；量化鲁棒性数据主要来自同组 ICLR 2024 后续论文（Reliability 论文正文，已核对原文）：

- **无攻击**：LeftHash 与 SelfHash 检测 AUROC 均 **> 0.999**（200+ token）。
- **机器改写攻击**（Llama-7B 水印生成，γ=0.25、δ=2.0、temperature 0.7）：
  - 11B DIPPER 改写模型和 gpt-3.5-turbo（GPT）改写，原文 T=200 时 AUC 下降 **0.05–0.15** 点；
  - 原文 T=600 时，尽管改写使文本变短（DIPPER 后约 500 token，GPT 后约 300 token），AUC 下降仍 **< 0.1** 点；
  - AUC@T 曲线：尽管 200–300 token 时攻击效果明显，**到约 600 token 时 GPT/DIPPER 攻击下 AUC 恢复到 > 0.9**。
- **人工改写**：14 名受试者动机性改写后，在 1e-5 FPR 下**平均约 800 token** 仍可检出水印。
- **Copy-Paste 混排**（仅 25% 水印、分散 3 处）：200 token 时 AUC 跌破 0.7，600 token 时低于 0.85——比改写攻击更有效。
- 核心机理：改写会「稀释」而非消除水印，n-gram 泄漏使水印随观察 token 数恢复。

### 1.5 开源实现（已核实可访问）

- **官方仓库**：https://github.com/jwkirchenbauer/LM-watermarking（注意：`jwkirchmeyer` 或全小写 `lm-watermarking` 是常见笔误，实际路径大小写为 `jwkirchenbauer/LM-watermarking`；直接 404 的是 `jwkirchmeyer/lm-watermarking`）
- 包含 `watermark_processor.py`（最小实现）、`extended_watermark_processor.py`（推荐扩展实现，支持 `seeding_scheme="selfhash"`）、gradio demo 与 HF Space。
- Reliability 变体在 `watermark_reliability_release/` 子目录。

### 1.6 本地复现最小条件

- **最低**：GPT-2 或 OPT-1.3B + 任一 ≥ 8 GB 显存 GPU（fp16 下甚至 CPU 也能跑 demo，只是慢）。水印逻辑是 LogitsProcessor，与任意 HF `AutoModelForCausalLM` 兼容。
- **论文配置**：OPT-6.7B（fp16 约 13 GB 显存，单张 24 GB 卡如 RTX 3090/4090 或 A6000 稳妥）；Reliability 论文实验均可在单张 RTX A4000–6000 上跑（原文 Hardware and Compute Details：全部为推理实验，单卡即可），DIPPER 11B 攻击模型需更大显存（他们用 A6000）。

---

## 二、SynthID-Text（Google DeepMind, Nature 2024）

### 2.1 元数据（已核实，来源：官方 GitHub 仓库引用块 + 多源交叉）

- **标题**：Scalable Watermarking for Identifying Large Language Model Outputs
- **第一作者**：Sumanth Dathathri（25 位作者，含 Abigail See, Po-Sen Huang, ... Demis Hassabis, Pushmeet Kohli 等）
- **年份**：2024；**发表处**：*Nature*, vol. 634, no. 8035, pp. 818–823, 2024 年 10 月（封面论文）
- DOI：10.1038/s41586-024-08025-4
- 官方 bibtex（来自 google-deepmind/synthid-text 仓库，全文照录）：

```bibtex
@article{Dathathri2024,
    author={Dathathri, Sumanth and See, Abigail and Ghaisas, Sumedh and Huang, Po-Sen and McAdam, Rob and Welbl, Johannes and Bachani, Vandana and Kaskasoli, Alex and Stanforth, Robert and Matejovicova, Tatiana and Hayes, Jamie and Vyas, Nidhi and Merey, Majd Al and Brown-Cohen, Jonah and Bunel, Rudy and Balle, Borja and Cemgil, Taylan and Ahmed, Zahra and Stacpoole, Kitty and Shumailov, Ilia and Baetu, Ciprian and Gowal, Sven and Hassabis, Demis and Kohli, Pushmeet},
    title={Scalable watermarking for identifying large language model outputs},
    journal={Nature},
    year={2024},
    month={Oct},
    day={01},
    volume={634},
    number={8035},
    pages={818-823},
    doi={10.1038/s41586-024-08025-4}
}
```

### 2.2 水印嵌入与检测原理（基于官方仓库与 BAAI/媒体对论文的详细解读）

**生成端——Tournament（锦标赛）采样**：不修改模型训练，只在采样层做改动。每步用（密钥 + 前 ngram_len−1 个 token）经哈希/PRNG 生成 m 层水印函数（g-values，每层为候选 token 生成 0/1 比特，实际实现用 Threefry 2x32 计数器型 PRNG、Bernoulli(0.5) 抽取，默认深度 m=30）。从 top-k 候选 token 中做 m 轮两两「比赛」，每轮按对应 g 函数值裁决（打平随机选择），胜者为输出 token。可证明当每场比赛恰好两个参赛者时为**单 token 非失真**（输出分布平均不变）；配置重复上下文掩码可做到**单序列非失真**——该文选择后者以平衡质量与可检测性。与 speculative decoding（推测采样）兼容，支持双密钥（draft/target 各一密钥）实现加速。

**检测端**：用同一密钥重算每个 token 的 g 值，检验水印文本的 g 值显著偏向 1。两种检测器：
- **Frequentist detector**：免训练，对每个 token 的 g 值做均值/求和检验，返回精确的二项分布 p 值（无需按文本长度调阈值）；
- **Bayesian detector**：可学习评分函数，检测率更高，但需针对**每个密钥**用水印/非水印数据训练（JAX/CPU 即可）。

低熵输出（低温、RLHF 后的模式坍缩、极确定的模型）会削弱可嵌入信息量，与其他生成期水印一致。

### 2.3 检测端是否需要生成端配合 / 能否事后检测黑盒文本

- **需要配合**：与 Kirchenbauer 方案同理，水印在生成时由采样程序嵌入；检测端只需密钥 + 相同 tokenizer（重算 g 值），不需模型权重。但**检测的 logits processor 配置必须与生成端一致**（仓库明确：检测所用 watermarking config 必须与生成相同）。
- **不能**事后检测第三方黑盒模型生成的文本（无水印则无从检测）。实验定位同为「复现水印」。
- 生产部署：已在 Gemini 实时流量上评估约 **2000 万条**真实回复，水印对文本质量无显著影响（用户盲评），推理延迟可忽略（来源：Nature 论文及多方报道）。

### 2.4 改写 / paraphrase 攻击鲁棒性

- 论文报告（经 Nature 新闻及 GoUpSec/新智元等对论文的转述，**未能直接核验 Nature 原文页面**——nature.com 在本次抓取中持续返回 503）：测试发现**即使被另一个 AI 模型改写，系统仍能识别水印**，且对较长文本鲁棒性显著更强、短文本较弱。SynthID 在同等失真约束下可检测性优于 Gumbel 采样（尤其低熵/低温场景）。
- 注意：这是对原论文的二手转述；具体多次改写后的 TPR 衰减曲线数字需取得论文全文后核实（见「信息缺口」）。

### 2.5 开源实现（已核实可访问）

- **官方仓库**：https://github.com/google-deepmind/synthid-text（Apache-2.0，明确声明仅参考实现、非生产用途）
- PyPI 包：`pip install synthid-text`（`synthid-text`）
- 提供 Colab notebook `synthid_text_huggingface_integration.ipynb`（Gemma3 270M IT / GPT-2 端到端生成 + 检测）与 speculative decoding notebook；文档 `docs/tournament.md` 含伪代码。

### 2.6 本地复现最小条件（来自仓库 README 原文）

- **最低**：Colab T4 级 GPU 即可跑 Gemma 3 270M IT 全流程；GPT-2 甚至纯 CPU/High-RAM runtime 可跑。需要 `transformers>=5.16`（mix-in 要求 v5）、PyTorch。
- Bayesian detector 训练与打分用 JAX（默认 CPU 构建即可，detector 很小；GPU 加速可装 `synthid-text[notebook,cuda]`）。
- 官方提醒：因 Gemma 各实现间的细微差异，本仓库复现的检测率/困惑度与论文报告值会有小幅波动。

---

## 三、文献元数据核实

### 3.1 SynthID-Text 论文

**现有记录**："Dathathri et al., 'Scalable Watermarking for Identifying Large Language Model Outputs', Nature 2024"

**核实结果：基本正确，无实质错误**。
- 第一作者与年份、刊物均无误；标题正确（Nature 官方页面标题小写化为 "Scalable watermarking for identifying large language model outputs"）。
- 可补充完整字段：Nature 634(8035): 818–823, 2024-10，DOI 10.1038/s41586-024-08025-4。正确 bibtex 见 §2.1。
- 唯一注意点：不要与更早的 SynthID 系列（图像/音频水印，2023 年 8 月发布）混淆；本文是 Text 分支的 Nature 正刊论文。

### 3.2 Fast-DetectGPT 论文

**现有记录**："Bao, Zhao, Teng, Yang, Zhang, ICML 2023"

**核实结果：作者列表正确，但发表处与年份错误**。
- 实际（来源：arXiv 2310.05130 官方页面）：
  - 标题：Fast-DetectGPT: Efficient Zero-Shot Detection of Machine-Generated Text via Conditional Probability Curvature
  - 作者：Guangsheng Bao, Yanbin Zhao, Zhiyang Teng, Linyi Yang, Yue Zhang（西湖大学 张岳团队等）
  - arXiv 首次提交 **2023 年 10 月 8 日**（这就是 "2023" 的来源），但正式发表为 **ICLR 2024**（arXiv Comments："ICLR 2024 camera version"），不是 ICML，也不是 2023 年发表。
- 官方代码：https://github.com/baoguangsheng/fast-detect-gpt（arXiv 摘要中给出）
- 正确 bibtex：

```bibtex
@inproceedings{bao2024fastdetectgpt,
  title     = {Fast-DetectGPT: Efficient Zero-Shot Detection of Machine-Generated Text via Conditional Probability Curvature},
  author    = {Bao, Guangsheng and Zhao, Yanbin and Teng, Zhiyang and Yang, Linyi and Zhang, Yue},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2024}
}
```

---

## 关键要点

- **两个水印方案均为生成端嵌入型**：检测端只需密钥（+ tokenizer），无需模型权重；但都无法对未加水印的第三方黑盒模型文本做事后检测——**实验只能「复现水印」，不能做黑盒事后检测**。若项目需要对黑盒文本做检测，应搭配 Fast-DetectGPT 等事后零样本检测器（正好与本次核实的三条文献互补）。
- Kirchenbauer 方案改写鲁棒性：DIPPER/GPT 改写后 AUC 下降 0.05–0.15 点，约 600 token 时 AUC 恢复 > 0.9；人工强改写后平均 800 token（FPR 1e-5）仍可检出。
- SynthID-Text：Tournament 采样 + Frequentist/Bayesian 双检测器，已在 Gemini 约 2000 万条真实回复上验证质量无损，官方开源实现门槛极低（T4 + Gemma 3 270M）。
- 文献核实：SynthID-Text 记录无误（补全为 Nature 634:818–823, 2024）；Fast-DetectGPT 应更正为 **ICLR 2024**（arXiv 2023-10 提交，作者列表无误）。
- 开源地址正字法：Kirchenbauer 仓库是 `jwkirchenbauer/LM-watermarking`（常见笔误 `jwkirchmeyer` 会 404）；SynthID 仓库是 `google-deepmind/synthid-text`。

## 额外考虑（信息缺口与来源限制）

- **SynthID-Text 原文未能直接抓取**：nature.com 全文页在本次调研中持续返回 HTTP 503，改写攻击的定量数据（多次改写后 TPR 衰减曲线、1% FPR 下的精确 TPR）来自 Nature 论文的多家二手转述（新智元、GoUpSec、科学网等），已标注；建议后续用机构订阅或本地 PDF 复核 Fig. 6/7 相关数据。
- SynthID 官方仓库 README 明确复现结果与论文会有小幅波动，属官方声明，实验预期管理时需考虑。
- Semantic Scholar API 限流（Too Many Requests），Fast-DetectGPT 作者列表改为 arXiv 官方页直接核实，结论可靠。
- 两方案共同弱点：低熵/贪心解码场景水印信号弱；DIPPER 等强改写会稀释而非消除水印，检出率随文本长度恢复。


> （注：文档部分内容可能由 AI 生成）