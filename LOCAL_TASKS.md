# 本地任务清单（需要项目成员执行的部分）

> 按方便的节奏推进即可，每完成一项在 PROGRESS.md 登记证据。

## 1. 冒烟测试（门禁 G0-2）——已收口（2026-12-29）：9 项本机实测，SynthID-Text 与官方 Binoculars 以替代方案登记（`report/substitutions.md` S-01/S-02）

**已完成**（耗时/硬件/结果见 `survey/notes.md` 冒烟表）：OpenAI RoBERTa、HC3 RoBERTa、RADAR、MAGE、GLTR（降级为 GLTR-lite）、binoculars_lite（GPT-2/蒸馏代理）、Fast-DetectGPT（按论文自实现 `fast_detect_gpt`，GPT-2 对，已跑全量 AUROC 0.9935）、DetectGPT（自实现 `detectgpt_lite` 仅 10 条冒烟；GPT-2 文本方向正确、ChatGPT 文本因打分模型失配方向反向）、Kirchenbauer 水印。权重在本地 `models/`（ModelScope / hf-mirror，SHA-256 已校验，不入库）。

**权重下载 / 校验**：

```bash
python3 tools/download_models.py --verify            # 校验本地 models/ 全部文件 SHA-256（清单 tools/models_manifest.json）
python3 tools/download_models.py --only gpt2,t5-small  # 按需下载缺失模型（ModelScope 直连 / hf-mirror 分块并行）
```

**以下两项已按替代方案登记收口（不影响 G0，保留为可选补跑）**：

- SynthID-Text：PyPI `synthid-text 0.2.1` 硬依赖 `jax[cuda]` + `numpy==1.26`，Windows CPU 环境装不起来；需 Linux/Colab 环境按官方 notebook 跑 10 条样本（替代见 S-01）
- 官方 Binoculars（Falcon-7B × 2，fp16 约 28 GB 显存）：需 GPU；`binoculars_lite` 只是代理，不能替代（替代见 S-02）
- （可选，非门禁）官方 DetectGPT：GPU 上按 `eric-mitchell/detect-gpt` 100 次扰动 + T5-large 复跑；官方 Fast-DetectGPT：GPU 上用 gpt-neo-2.7B / llama3-8b 对复跑论文级数值

## 2. 多模型样本生成（门禁 G1 多模型切片）

```bash
export OPENAI_BASE_URL=<你的端点，OpenAI 兼容即可>
export OPENAI_API_KEY=<你的 key>
export MODEL_NAME=<模型名，如 gpt-4o-mini / qwen-max / claude-...>
python3 src/generate_ai_samples.py --language en --repeat 3
# 中文版：--language zh；换 MODEL_NAME 再跑一轮即得到多模型切片
```

- 产出：`data/generated/<model>-<lang>.jsonl`，之后并入 samples.jsonl

## 3. 人类对照文本（只能由人完成）

- 按 `config/prompt_templates.json` 的 4 文体 × 6 题目（24 题）**手写**人类侧文本
- 每篇记录：撰写者、耗时；随文件附「无 AI 参与」声明
- 严禁用任何 AI 工具生成或润色人类侧样本（那会让整个实验失效）

## 4. 环境准备

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt   # 本地跑检测器前执行
```

## 5. 发布开源仓库（S7 · G7 剩余动作，需 GitHub 账号）

> 2026-12-29 更新：本地 `git init` + 首次提交已完成（`main` 分支；`.gitignore` 已排除 `models/`、`.venv/` 与 `data/raw/all.jsonl` 原始全集）。只需补做远程推送：

```bash
cd ai-text-detection-study
git remote add origin https://github.com/<你的用户名>/ai-text-detection-study.git
git push -u origin main
# 建议发布后：GitHub 页面勾选 About 栏的 License(MIT) 与 Topic（ai-detection / academic-integrity）
```

仓库已达到发布状态：双语 README、LICENSE、一键自测链、权重清单与校验脚本、全部实验数据与图表在包内。


> （注：文档部分内容可能由 AI 生成）