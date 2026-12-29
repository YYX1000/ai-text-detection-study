# 冒烟测试指引（S0 · 门禁 G0-2）

> 目标：每个入选检测器跑通 10 条样本，记录耗时与硬件，填入 `survey/notes.md` 的冒烟记录表。
> 建议冒烟样本：5 条人类文本 + 5 条 AI 文本（S1 正式样本库建立前的临时样本即可，如自写短文 + 任意模型生成短文，每条 ≥ 200 字/词）。

## 0. 环境

```bash
python -m venv .venv && source .venv/bin/activate
pip install torch transformers pandas scikit-learn sentence-transformers datasets matplotlib
```

## 1. OpenAI RoBERTa detector（CPU ✅）

```python
from transformers import AutoModelForSequenceClassification, AutoTokenizer
tok = AutoTokenizer.from_pretrained("openai-community/roberta-base-openai-detector")
model = AutoModelForSequenceClassification.from_pretrained("openai-community/roberta-base-openai-detector")
# 逐条推理，取 softmax 概率，记录单条耗时
```

## 2. HC3 RoBERTa（CPU ✅）

同上，模型名换为 `Hello-SimpleAI/chatgpt-detector-roberta`（中文版 `Hello-SimpleAI/chatgpt-detector-roberta-chinese`），`truncation=True, max_length=512`。

## 3. RADAR（CPU 推理 ✅）

```bash
git clone https://github.com/IBM-Labs/RADAR
# 依赖见 env/radar_core.yaml；推理示例见 README / radar_examples.ipynb
```
权重：`TrustSafeAI/RADAR-Vicuna-7B`；若 HF 拉取异常，以官方 README 为准本地 `from_pretrained` 验证。

## 4. MAGE（CPU ✅，长文慢）

```python
# HF yaful/MAGE，Longformer，≤ 4096 token；label 0 = machine, 1 = human
```

## 5. Fast-DetectGPT（小模型 CPU demo ✅）

```bash
git clone https://github.com/baoguangsheng/fast-detect-gpt
python scripts/local_infer.py --sampling_model_name gpt2 --scoring_model_name gpt2
```
说明：论文级精度需 gpt-neo-2.7B 或 llama3-8b 对（需 GPU）；冒烟只验证管线，GPT-2 对即可。

## 6. DetectGPT（CPU 慢 ✅）

```bash
git clone https://github.com/eric-mitchell/detect-gpt
# 按仓库 instructions 跑 demo；打分模型换 GPT-2，扰动器 t5-small/base
# 注意 ~100 次扰动，CPU 单条分钟级，10 条样本预计 <1 小时
```

## 7. GLTR（官方仓库旧环境；建议降级方案）

官方仓库为 2019 年代码（旧版 PyTorch），若环境适配失败，降级方案：在 S2 管线内自实现 GLTR-lite（用 transformers 计算 top-10/top-100 token 占比 + 逻辑回归），原理与论文一致。

## 8. Binoculars（需 GPU ❌ 无 GPU 时的替代）

```bash
git clone https://github.com/ahans30/Binoculars && pip install -e .
```
- 有 GPU（fp16 ≥ 30 GB 显存）：本地跑通 10 条样本。
- 无 GPU：用官方 HF Space（huggingface.co/spaces/tomg-group-umd/Binoculars）在线测 10 条样本，门禁按「有条件通过」登记（G0-2 硬性项的补偿措施：S2 阶段以论文报告数据 + 在线小样本结果共同支撑）。

## 9. Kirchenbauer 水印（CPU 慢 ✅ / 8 GB GPU 稳妥）

```bash
git clone https://github.com/jwkirchenbauer/LM-watermarking
# 注意正字法是 jwkirchenbauer/LM-watermarking（jwkirchmeyer 会 404）
# demo.py / gradio_demo；--model_name gpt2 冒烟即可；复现论文用 OPT-1.3B/6.7B
```

## 10. SynthID-Text（CPU ✅）

```bash
pip install synthid-text
# 官方 Colab: synthid_text_huggingface_integration.ipynb（Gemma 270M / GPT-2 端到端生成+检测）
# Bayesian 检测器训练默认 JAX CPU 构建即可
```

## 冒烟记录要求

每项记录到 `survey/notes.md` 记录表：跑通与否、单条/10 条总耗时、硬件（CPU 型号 / GPU 型号与显存）、异常与解决办法。全部完成后 G0-2 即可勾选通过。


> （注：文档部分内容可能由 AI 生成）