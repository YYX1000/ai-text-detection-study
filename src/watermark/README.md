# 水印专项（S3 双轨 B 线 · 门禁 G3-5）

## 定位

两个水印方案（Kirchenbauer、SynthID-Text）均为**生成端嵌入**型，只能「复现水印」，
不能对第三方黑盒文本事后检测（见 survey/03_watermark_schemes.md）。

## 文件

- `kirchenbauer.py`：绿/红表哈希切分 + 检测 z 分数 + HF 生成端 LogitsProcessor。
  自测（无依赖）：`python3 src/watermark/kirchenbauer.py --self-test`
- `run_watermark_experiment.py`：改写强度 → 水印检出率衰减实验。
  - `--synthetic`：无依赖模拟模式，仅验证管线与图表（不作为实验结论）
  - 默认模式：真实生成 + 改写 + 检测（需 transformers，GPU 更佳）

## 真实实验流程（本地执行）

```bash
# 1. 生成带水印文本并测基线检出
python3 src/watermark/run_watermark_experiment.py --model gpt2 --n 50 --evader paraphrase
# 2. 图表
python3 figures/fig_watermark_decay.py --results data/watermark_decay.csv
```

改写手段复用 `src/evaders/`（prompt_rewrite / paraphrase / backtranslate），
改写强度即衰减曲线的横轴（light / medium / heavy）。

## SynthID-Text（论文结论复核轨）

官方实现门槛极低（Colab T4 + Gemma 270M）：

```bash
pip install synthid-text
# 官方 Colab: synthid_text_huggingface_integration.ipynb
# 仓库: github.com/google-deepmind/synthid-text
```

按官方 notebook 跑通生成+检测后，用同样的改写强度序列复测检出率，
与 Kirchenbauer 曲线并排比较（SynthID 声称对 AI 改写更鲁棒，是待验证点）。

## 已知锚点（对照用，来自 ICLR 2024 Reliability 论文）

- DIPPER/GPT-3.5 改写后 AUC 下降 0.05–0.15
- 约 600 token 时攻击下 AUC 恢复 >0.9
- copy-paste 混排比改写更有效（25% 水印混入时 200 token AUC 跌破 0.7）


> （注：文档部分内容可能由 AI 生成）