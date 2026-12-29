# 调研与资源评估笔记（S0 产出）

## 冒烟测试记录（G0-2）

> 2026-12-28 在本地环境执行：Windows 11，CPU Intel64 Family 6 Model 170（18 逻辑核），31.6 GB 内存，**无 GPU**；`.venv` 内 torch 2.16.0+cpu / transformers 5.27.1。权重本地路径 `models/`（已加入 .gitignore，不随仓库分发），来源与校验见下方「本地权重」。
> 冒烟样本：`data/smoke10.jsonl`（5 条人类 + 5 条 AI，取自 samples.jsonl）。
> 注：表内「全量耗时」为 v1 样本库（测试 666 + 校准 166 条）的实测值；2026-12-29 样本库扩充到 920 条（测试 744 / 校准 176，open_qa 追加 44 对，见 `data/build_log.md`），新增 88 条用同一批适配器补跑、`gltr_lite` 在 176 条新校准集上重拟合并重算全部 744 条测试样本；表中 AUROC 已更新为 v2 数值（详见 `report/flaw_analysis.md` §1.1）。

| 检测器 | 10 条样本跑通 | 单条/总耗时 | 硬件 | 备注 |
| --- | --- | --- | --- | --- |
| OpenAI RoBERTa | ✅ 10/10（全量 666 条 0 失败） | 冒烟约 0.4 s/条；全量 666 条 401.5 s（0.60 s/条），校准 166 条 81.1 s | CPU | `openai-community/roberta-base-openai-detector`（ModelScope 镜像，SHA-256 核对一致）；score=P(fake)。全量 AUROC 0.9807（v2，744 条） |
| HC3 RoBERTa | ✅ 10/10（全量 0 失败） | 冒烟 4.2 s/10 条；全量 349.6 s（0.52 s/条），校准 109.6 s | CPU | `Hello-SimpleAI/chatgpt-detector-roberta`（ModelScope 副本 `kylez97/chatgpt_detector_roberta/chatgpt-detector-roberta`，config 与原版一致）；score=P(ChatGPT)。全量 AUROC 0.9999 |
| RADAR | ✅ 10/10（全量 0 失败） | 冒烟 15.0 s/10 条；全量 884.5 s（1.33 s/条），校准 198.1 s | CPU | `TrustSafeAI/RADAR-Vicuna-7B`（hf-mirror 分块下载 + SHA-256 校验）。config 无 id2label，按官方 HF Space `app.py`：`log_softmax(logits)[:,0]` = AI 生成（下标 0）。全量 AUROC 0.8652（v2；校准阈值 0.9988，TPR 仅 1.3%——小校准集下阈值不稳定，见 flaw_analysis §1.1） |
| MAGE | ✅ 10/10（全量 0 失败） | 冒烟 13.6 s/10 条；全量约 1.36 s/条（续跑 350 条 753.4 s），校准 308.3 s | CPU | `yaful/MAGE`（hf-mirror，SHA-256 校验）。Longformer 输入自动 pad 到 512 倍数（有提示日志）；label 0=machine。全量 AUROC 0.9897（v2） |
| Fast-DetectGPT（GPT-2 对） | ✅ 10/10（全量 0 失败，**按论文自实现**） | 冒烟 5.2 s/10 条；全量 666 条 418.3 s（0.63 s/条），校准 166 条 102.6 s | CPU | 官方仓库 GitHub 不可达 → 按论文 arXiv:2310.05130 Algorithm 1 + Appendix B 解析解在 `run_detector.py` 实现 `fast_detect_gpt`（采样=打分=本地 GPT-2，单次前向）。全量 AUROC 0.9935 / TPR 92.7%（v2，744 条，阈值 2.9581） |
| DetectGPT | ⚠️ `detectgpt_lite` 自实现冒烟 10/10 跑通，方向异常（见备注） | 冒烟 304.5 s/10 条（k=20 次扰动/条） | CPU | 按论文 arXiv:2301.11305 Algorithm 1 自实现（GPT-2 打分 + t5-small mask-filling，k=20；官方默认 k=100 + T5-large）。GPT-2 生成文本验证方向正确（d=2.73–4.71 > HC3 人类均值 2.17），但对 ChatGPT-3.5 文本反向（AI 均值 0.83 < 人类 2.17）——曲率假设要求打分模型≈生成源模型，黑盒失配下失效；未做全量 |
| GLTR | ✅ 以降级方案落地（GLTR-lite） | 随全量管线运行 | CPU | 官方 2019 仓库未适配；自实现 top-10/top-100 占比 + 平均对数概率 + 逻辑回归（校准集拟合），重拟合后全量 AUROC 0.9940 / TPR 84.4%（v2，阈值 0.9326） |
| Binoculars | ⚠️ 官方模型未跑；`binoculars_lite`（gpt2/distilgpt2 代理对）✅ 全量跑通 | lite：冒烟 4.1 s/10 条；全量 357.5 s（0.54 s/条），校准 88.4 s | CPU | 官方 Falcon-7B×2 需 ≥28 GB 显存 GPU，本机无 GPU 未运行；lite 为代理实现：修正方向后全量 AUROC 仅 0.6003（v2），且 5 文体中 eli5/open_qa 方向相反（见 `report/flaw_analysis.md`），**不能代表官方 Binoculars**，仅作管线演示 |
| Kirchenbauer 水印 | ✅（此前真实运行） | 20 条 GPT-2 水印文本生成 + 混排 1600 次试验 | CPU | `data/watermark_samples.jsonl`（20 条全部检出，z 9.8–14.1）、`data/watermark_decay.csv`；`kirchenbauer.py --self-test` 通过 |
| SynthID-Text | ⬜ 未执行（环境阻塞） | | | PyPI `synthid-text 0.2.1` 硬依赖 `jax[cuda]` + `numpy==1.26`，Windows CPU 环境无法安装；文献对照见 `data/literature_benchmarks.md` |

**G0-2 状态（2026-12-29 收口）**：10 项中 9 项有本机 CPU 运行记录（OpenAI / HC3 / RADAR / MAGE / GLTR-lite / binoculars_lite 代理 / Fast-DetectGPT 自实现 / DetectGPT-lite 冒烟 / Kirchenbauer），剩余两项按 GATES「替换实现不可用的检测器」条款以明确标注的替代方案收口：SynthID-Text（PyPI 包硬依赖 `jax[cuda]`，Windows CPU 装不上）→ 以 Kirchenbauer 实测 + 文献对照替代（`report/substitutions.md` S-01）；官方 Binoculars（需 ≥28 GB 显存 GPU）→ 以 binoculars_lite 代理（已标注不可代表官方）+ 文献对照替代（S-02）。官方 Fast-DetectGPT / DetectGPT 的替代见 S-03 / S-04。G0 门禁据此标记通过。

### 本地权重与下载（2026-12-28 补充）

- 网络条件：`huggingface.co` 直连超时；`pypi.org`、`www.modelscope.cn`、`hf-mirror.com` 可达。
- 下载策略：ModelScope 直连约 3 MB/s，用于 `openai-community/roberta-base-openai-detector`、`kylez97/chatgpt_detector_roberta`（HC3 副本）、`openai-community/gpt2`、`distilbert/distilgpt2`、`AI-ModelScope/t5-small`（DetectGPT 扰动器）；ModelScope 没有的 `yaful/MAGE` 与 `TrustSafeAI/RADAR-Vicuna-7B` 走 hf-mirror 分块并行（约 2 MB/s）。
- 所有 `.safetensors` / `.bin` 下载后均与官方 SHA-256 核对一致。注意：hf-mirror 并行分块下载首轮曾产出损坏的 RADAR 权重（加载后 logits 为 NaN），重下并校验后修复——**下载后必须校验哈希**。
- 权重许可（不随仓库分发，仅本地下载使用）：RADAR-Vicuna-7B 为非商用许可（继承 Vicuna-7B v1.1，模型卡明示不可用于商业活动）；MAGE 为 Apache-2.0；HC3 检测器出自 Hello-SimpleAI；GPT-2 / distilgpt2 按其原始许可使用。
- 运行方式（`models/` 不入库，路径通过环境变量指定，和已有的 `GPT2_PATH` 约定一致）：

```bash
export OPENAI_DETECTOR_PATH=models/roberta-base-openai-detector
export HC3_DETECTOR_PATH=models/chatgpt-detector-roberta
export RADAR_DETECTOR_PATH=models/RADAR-Vicuna-7B
export MAGE_DETECTOR_PATH=models/MAGE
export GPT2_PATH=models/gpt2 GPT2_PERFORMER_PATH=models/distilgpt2 DETECTGPT_PERTURB_MODEL=models/t5-small
.venv/Scripts/python.exe src/run_detector.py --detectors openai,hc3,radar,mage,ppl_baseline,gltr_lite,binoculars_lite \
    --calibration data/calibration.jsonl --input data/samples.jsonl --output data/results_basic.csv
```

## 资源结论（G0-3）

**本地可跑清单（CPU 即可）：**
- OpenAI RoBERTa（openai-community/roberta-base-openai-detector，约 500 MB）——已在本机实际运行
- HC3 RoBERTa（英文/中文版，约 500 MB）——已在本机实际运行
- RADAR 推理（TrustSafeAI/RADAR-Vicuna-7B，约 1.4 GB，CPU 推理可行；训练不需复现）——已在本机实际运行
- MAGE（Longformer 约 149M，长文 CPU 偏慢）——已在本机实际运行
- Fast-DetectGPT demo（GPT-2 对可 CPU 跑通，论文级精度需 2.7B–8B 模型对 + GPU）
- DetectGPT demo（GPT-2 + t5-small，CPU 单条分钟级）
- Kirchenbauer 水印全流程（GPT-2 CPU 慢跑可通；复现论文数据建议 OPT-1.3B/6.7B + ≥ 8 GB GPU）
- SynthID-Text 全流程（GPT-2 纯 CPU 可跑；官方推荐 Colab T4 + Gemma 270M）
- GLTR：官方仓库为 2019 年旧环境，适配失败则降级为 S2 管线内自实现「top-k 特征 + LR」——已按降级方案运行

**需 GPU 清单：**
- Binoculars（Falcon-7B × 2，fp16 约 28 GB 显存；无 GPU 时以 HF Space 在线 demo 小样本验证，门禁按有条件通过处理）——本机无 GPU，用 gpt2/distilgpt2 代理 lite 版仅能演示管线，不替代官方模型
- Fast-DetectGPT 论文级精度（gpt-neo-2.7B 或 llama3-8b-instruct 对）

**API 依赖清单（S1/S3 使用）：**
- 文本生成：2–3 个模型的 API（GPT / Claude / Qwen 或本地开源模型）
- 规避手段：回译需翻译模型（可用本地 MarianMT 免 API）；DIPPER 官方需申请，替代方案为自建 paraphrase pipeline 或用 RADAR 论文中的 paraphraser 设置

**放弃项及理由：**
- **SynthID-Text（S-01）**：PyPI `synthid-text 0.2.1` 硬依赖 `jax[cuda]` + `numpy==1.26`，本机 Windows CPU 环境无法安装；以已实测的 Kirchenbauer 水印 + 文献 [dathathri2024synthid] 对照替代，不进入本项目实测
- **官方 Binoculars（S-02）**：Falcon-7B × 2 需 ≥28 GB 显存，本机无 GPU；以 `binoculars_lite` 代理（仅管线演示，不计为官方结果）+ 文献 [hans2024binoculars] 对照替代
- **官方 Fast-DetectGPT / DetectGPT 原实现（S-03/S-04）**：GitHub 直连不可达且需更大模型/GPU；分别以按论文自实现的 `fast_detect_gpt`（全量实测）与 `detectgpt_lite`（冒烟）+ 文献对照替代
- OpenAI 原版 GitHub 仓库（404）→ 改用 HF openai-community 镜像
- gltr.io 在线 demo（SSL 证书异常）→ 走本地仓库
- GPTZero、Turnitin 等商业检测器 → 闭源不可复现，仅在调研笔记中引用其公开声明，不进入实验
- 对黑盒文本做「水印检测」的设想 → 两方案均为生成端嵌入型，不可能实现；水印实验定位为「复现水印」

## 冒烟测试外的 G0 补充结论

- 文献库已按调研结果修正：Fast-DetectGPT → ICLR 2024；RADAR → NeurIPS 2023（Hu, Chen & Ho）；SynthID-Text 补全 Nature 卷期页码与 25 位作者；新增 MAGE（ACL 2024）与 Kirchenbauer Reliability 论文（ICLR 2024）。
- 规避实验锚点数据（S3 复现验证用）：DIPPER 使 DetectGPT 检出 70.3%→4.6%；RADAR 被自适应改写降 TPR@1%FPR 约 64%；Kirchenbauer 水印在约 600 token 时 AUC 恢复 >0.9。


> （注：文档部分内容可能由 AI 生成）