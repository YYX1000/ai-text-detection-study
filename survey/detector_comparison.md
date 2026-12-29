# 开源检测器原理对比表（S0 产出 · 门禁 G0-1）

> 已完成三路并行调研并交叉核实（详见 survey/01、02、03 三份报告），覆盖 4 类原理、10 个方案，满足 G0-1（≥ 4 类原理、≥ 5 个方案）。冒烟测试列已更新为 2026-12-28 本地实测结果（详见 `survey/notes.md`）。

| 类别 | 名称 | 论文/年份 | 核心假设 | 输入要求 | 输出形式 | 计算开销 | 开源地址 | 已知局限 | 冒烟测试 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 困惑度/统计 | GLTR | ACL Demo 2019 | 机器文本倾向从分布头部采样，词级 top-k 排名整体偏高；人类更常用尾部词 | 1 个 LM 完整权重（GPT-2/BERT 级，需全词表排名） | 可视化：token 着色 + top-k 桶/概率/熵三直方图；论文中 top-k 特征 + LR 得 AUC 0.87 | 低（0.5–1.4 GB 权重，CPU 可跑） | github.com/HendrikStrobelt/detecting-fake-text | 定位人机协作而非自动检测；尾部采样可规避；2019 年代码环境老旧；短文本统计噪声大（论文数据：人 54%→72%） | ✅ 以降级方案 GLTR-lite 跑通全量（v2 AUROC 0.9940 / TPR 84.4%，CPU） |
| 扰动对比 | DetectGPT | ICML 2023 | 生成文本位于对数概率面的局部极大值，对小扰动敏感（概率曲率） | 源/替代 LM 的 log prob + T5 扰动器 | 单一分数 d(x)（原文与扰动样本 log prob 之差） | 高：默认 ~100 次扰动 ≈ 200+ 次前向，四者最慢 | github.com/eric-mitchell/detect-gpt | DIPPER 改写后检出率 70.3%→4.6%（FPR=1%）；黑盒测 ChatGPT/GPT-4 仅 0.7225 AUROC；短文本方差大 | ⚠️ detectgpt_lite 自实现冒烟跑通（k=20、t5-small）：GPT-2 文本方向正确，ChatGPT-3.5 文本黑盒失配反向；未全量 |
| 扰动对比 | Fast-DetectGPT | ICLR 2024 | 条件概率曲率：用采样模型条件分布替代显式扰动，无需采样 | 采样模型 + 打分模型两个本地 LM 权重（instruct/base 对） | 单一分数 + 机器生成概率 | 中：仅 2 次前向，比 DetectGPT 快 340×；论文级精度需 gpt-neo-2.7B / llama3-8b 对 | github.com/baoguangsheng/fast-detect-gpt | 白盒平均 AUROC 0.9887，黑盒（ChatGPT/GPT-4）0.9338；改写后仍有明显下降（精确数字需查正文表格）；短文本信号弱 | ✅ 按论文自实现并跑通全量（v2 AUROC 0.9935 / TPR 92.7%，GPT-2 对，CPU） |
| 交叉感知 | Binoculars | ICML 2024 | 近缘 LLM 预训练数据重叠，机器文本在两个模型间的交叉困惑度异常一致 | 两个本地 LM：Falcon-7B（observer）+ Falcon-7B-Instruct（performer） | 单一分数 + 全局固定阈值 | 高：fp16 约 28 GB 显存，四者中本地门槛最高，需 GPU | github.com/ahans30/Binoculars | 官方承认非英文明显偏弱；0.01% FPR 下检出 >90%；短文本区分度低 | ⚠️ 官方模型需 ≥28 GB 显存未跑；binoculars_lite 代理对已跑通全量（v2 AUROC 0.60，仅演示管线） |
| 分类器 | OpenAI GPT-2 detector | arXiv 2019（Release Strategies） | RoBERTa 在 WebText vs GPT-2 配对样本上端到端二分类 | 英文文本（建议 ≥ 50 token） | real / fake 概率 | 低（125M/355M 参数，CPU 可跑） | HF openai-community/roberta-base-openai-detector（原 GitHub 仓库已 404，改用 HF 镜像） | 分布漂移最严重：对 GPT-3 后新模型 OOD 场景性能显著退化（定性；「TPR@1%FPR 最低 0%」出自 [tufts2024practical] 对 RADAR/Binoculars/Fast-DetectGPT 等 7 个检测器的实测，不含本模型） | ✅ 已跑通全量（v2 AUROC 0.9807 / TPR 64.8%，CPU，约 1 GB 内存） |
| 分类器 | HC3 RoBERTa | arXiv 2023（HC3） | RoBERTa 在 HC3（ChatGPT vs 人类 QA）上微调 1 epoch | 英文/中文单段文本（≤ 512 token） | ChatGPT / Human 概率 | 低（125M，CPU 可跑） | HF Hello-SimpleAI/chatgpt-detector-roberta（中文版 chatgpt-detector-roberta-chinese） | 问答体裁绑定、易过拟合结构化措辞；对 GPT-4/Claude 漂移；被 DIPPER 显著绕过 | ✅ 已跑通全量（v2 AUROC 0.9999 / TPR 100%，CPU） |
| 分类器/对抗 | RADAR | NeurIPS 2023 | paraphraser 与 detector 对抗联合训练（GAN 式），detector 为 roberta-large | 英文单段文本（≤ 512 token） | AI 生成概率（0–1） | 推理低（355M，CPU 可跑）；训练需 GPU + paraphraser 联训 | github.com/IBM-Labs/RADAR（权重 TrustSafeAI/RADAR-Vicuna-7B） | 自适应改写仍可降 TPR@1%FPR 约 64%；「LLM 改写人类文本」场景召回 66.8%→12.2%（ARB 基准） | ✅ 已跑通全量（v2 AUROC 0.8652；校准阈值 0.9988 下 TPR 仅 1.3%，CPU，约 2 GB 内存） |
| 分类器 | MAGE | ACL 2024 | Longformer 混合 10 领域 × 27 个 LLM 共 44.7 万条样本训练，显式抗分布漂移 | 长文本（≤ 4096 token） | machine / human 概率 | 低中（149M，CPU 可跑，长文慢） | HF yaful/MAGE（github.com/yafuly/MAGE） | GPT-4 生成 + paraphrase 后显著下降；多篇攻击论文以其为靶且成功 | ✅ 已跑通全量（v2 AUROC 0.9897 / TPR 84.7%，CPU，Longformer 长文较慢） |
| 水印 | Kirchenbauer 词表水印 | ICML 2023 | 哈希把词表分绿/红表，生成端给绿表 logit 加 δ 偏置；检测端统计绿词占比的 z 分数 | 需控制生成端（LogitsProcessor 嵌入）+ 检测密钥；无需模型权重 | z 分数 + p 值 | 低（GPT-2/OPT-1.3B 即可；≥ 8 GB GPU 稳妥，CPU 可慢跑 demo） | github.com/jwkirchenbauer/LM-watermarking | 改写稀释而非消除：DIPPER/GPT 改写后 AUC 降 0.05–0.15，约 600 token 时恢复 >0.9；copy-paste 混排比改写更有效；h=1 LeftHash 可被逆向，保密部署需 SelfHash | ✅ 已跑通（20 条真实水印生成 + 混排攻击，CPU） |
| 水印 | SynthID-Text | Nature 2024（634:818–823） | Tournament 锦标赛采样嵌入 g 值水印，单序列非失真；双检测器（Frequentist 免训练 / Bayesian 需按密钥训练） | 需生成端配合，检测端同配置 + 密钥；无需模型权重 | p 值（Frequentist）/ 分数（Bayesian） | 低（Colab T4 + Gemma 270M 即可复现；GPT-2 纯 CPU 可跑） | github.com/google-deepmind/synthid-text（pip install synthid-text） | 无法对第三方黑盒文本事后检测；低熵/低温场景信号弱；被 AI 改写后仍可识别但短文本较弱（论文 Fig. 数据待全文复核） | ⬜ 未执行（PyPI 包依赖 jax[cuda]，Windows CPU 无法安装；文献对照） |

## S0 关键结论（供 S1/S2 决策）

1. **检测器名单建议（本地可复现优先）**：Fast-DetectGPT、OpenAI RoBERTa、HC3 RoBERTa、RADAR、MAGE 五个为事后检测主力；GLTR 以「top-k 特征 + LR」形式并入自建管线；Binoculars 视 GPU 资源决定（无 GPU 则以 HF Space demo 做小样本验证 + 论文结论复核，门禁有条件通过）。
2. **水印双轨定位**：Kirchenbauer 与 SynthID 均为「生成端嵌入」型，检测端只需密钥，**不能对黑盒文本事后检测**——实验定位为「复现水印」：自建水印生成 + 检测管线，测改写强度对检出率的衰减（S3 水印专项）。
3. **CPU/GPU 边界**：CPU 全流程可跑的有 OpenAI / HC3 / RADAR / MAGE / Kirchenbauer(GPT-2) / SynthID(GPT-2) / Fast-DetectGPT(小模型 demo)；必须 GPU 的只有 Binoculars 与论文级精度的 Fast-DetectGPT。
4. **已知规避结论基线（S3 对照用）**：DIPPER 改写对 DetectGPT 70.3%→4.6%；RADAR 被自适应改写降 TPR@1%FPR 64%；水印在 ~600 token 时 AUC 恢复 >0.9——这些是后续复现验证的锚点。


> （注：文档部分内容可能由 AI 生成）