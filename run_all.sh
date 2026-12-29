#!/usr/bin/env bash
# 一键复现：按门禁顺序串联各阶段（各阶段完成后逐行取消注释）
set -euo pipefail

# Windows 控制台默认 GBK 无法编码同形字/零宽字符/• 等 Unicode 输出，统一强制 UTF-8
export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1

echo "[S1] 构建样本库（HC3 已下载时跳过下载）"
python3 src/build_samples.py --validate

echo "[S2] 基础检测实验"
# 真实检测器（需 pip install -r requirements.txt；按机器资源取舍）
# python3 src/run_detector.py \
#     --detectors openai,hc3,radar,mage,ppl_baseline,gltr_lite,binoculars_lite \
#     --calibration data/calibration.jsonl \
#     --input data/samples.jsonl --output data/results_basic.csv
# 阈值校准（只读校准集，G2-2）
# python3 src/run_detector.py --detectors openai,hc3,radar,mage,ppl_baseline,gltr_lite \
#     --calibration data/calibration.jsonl \
#     --input data/calibration.jsonl --output data/results_calibration.csv
# python3 src/calibrate.py --results data/results_calibration.csv
# python3 src/evaluate.py --results data/results_basic.csv

echo "[S3] 规避对照实验"
# 4 种 API 手段需配置 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME
# python3 src/evaders/run_evaders.py \
#     --evaders unicode,prompt_rewrite,paraphrase,backtranslate,cross_model_rewrite \
#     --input data/samples.jsonl --output data/evaded_pairs.jsonl
# python3 src/run_detector.py --input data/evaded_pairs.jsonl --text-field new_text \
#     --carry evader,strength --output data/results_evaded.csv

echo "[S3] 水印专项"
# python3 src/watermark/run_watermark_experiment.py --model gpt2 --n 50 --evader paraphrase

echo "[S4+] 图表生成"
# python3 figures/fig_roc.py --results data/results_basic.csv
# python3 figures/fig_scores.py --results data/results_basic.csv
# python3 figures/fig_metrics.py
# python3 figures/fig_heatmap.py --baseline data/results_basic.csv --evaded data/results_evaded.csv
# python3 figures/fig_evade_bar.py --baseline data/results_basic.csv --evaded data/results_evaded.csv
# python3 figures/fig_watermark_decay.py --results data/watermark_decay.csv

echo "=== 自测模式（无依赖环境验证管线） ==="
python3 src/watermark/kirchenbauer.py --self-test
python3 src/evaders/unicode_perturb.py --self-test
python3 src/run_detector.py --detectors demo --input data/samples.jsonl --output data/demo/results_demo.csv
python3 src/run_detector.py --detectors demo --input data/calibration.jsonl --output data/demo/results_cal_demo.csv
python3 src/calibrate.py --results data/demo/results_cal_demo.csv
python3 src/evaluate.py --results data/demo/results_demo.csv --output data/demo/metrics_demo.csv
echo "全部完成。真实实验步骤见 GATES.md 与 README.md。"
