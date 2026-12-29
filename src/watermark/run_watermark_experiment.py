"""S3 · 水印专项实验：改写强度 vs 水印检出率衰减（门禁 G3-5）

两种模式:
  --synthetic  无依赖的模拟模式（本沙箱/CI 用）:
      按「改写后仍残留的水印 n-gram 比例 c」模拟攻击（light c=0.6 / medium c=0.3 /
      heavy c=0.1，依据 ICLR 2024 Reliability 论文的『改写稀释而非消除』结论），
      蒙特卡洛计算各强度下 TPR@z=4，输出 data/demo/watermark_decay_demo.csv。
      ⚠ 模拟结果仅用于验证管线与图脚本，不作为实验结论。
  默认模式（需 transformers + GPU 环境）:
      用 kirchenbauer.generate() 生成带水印文本 -> 依次施加 light/medium/heavy
      改写（复用 src/evaders/）-> detect() 检出率统计 -> data/watermark_decay.csv

用法:
  python3 src/watermark/run_watermark_experiment.py --synthetic
  python3 src/watermark/run_watermark_experiment.py --model gpt2 --n 50
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from watermark.kirchenbauer import WatermarkKey  # noqa: E402

RESIDUAL = {"light": 0.6, "medium": 0.3, "heavy": 0.1}  # 改写后保留的原水印 token 比例（模拟参数）


def synthetic_mode(out_path, n_trials=200, T=300, seed=42):
    rng = random.Random(seed)
    key = WatermarkKey()
    rows = [["strength", "avg_tokens", "tpr", "n_trials"]]
    # 原文基线（无改写）
    tprs = {s: [] for s in ["original"] + list(RESIDUAL)}
    for _ in range(n_trials):
        # 生成一段"水印文本"的 token 绿/红标记序列: 命中率 ~0.9（delta 偏置后）
        flags_wm = [1 if rng.random() < 0.9 else 0 for _ in range(T)]
        # original: 全部保留
        tprs["original"].append(_z(flags_wm, key.gamma) > 4)
        # 改写: 保留比例 c 的原 token，其余为未加水印模型的输出（命中率 ~gamma）
        for strength, c in RESIDUAL.items():
            kept = [f for f in flags_wm if rng.random() < c]
            new = [1 if rng.random() < key.gamma else 0 for _ in range(T - len(kept))]
            seq = kept + new
            rng.shuffle(seq)
            tprs[strength].append(_z(seq, key.gamma) > 4)
    for strength in ["original"] + list(RESIDUAL):
        tpr = sum(tprs[strength]) / n_trials
        avg_tok = T if strength == "original" else int(T * (RESIDUAL.get(strength, 1) + (1 - RESIDUAL.get(strength, 1))))
        rows.append([strength, T, round(tpr, 4), n_trials])
        print(f"{strength:8s} TPR@z=4: {tpr:.1%}")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    print(f"已写入 {out_path}（模拟数据，仅验证管线）")
    print(f"下一步: python3 figures/fig_watermark_decay.py --results {out_path}")


def _z(flags, gamma):
    import math
    T = len(flags)
    n_green = sum(flags)
    return (n_green - gamma * T) / math.sqrt(gamma * (1 - gamma) * T)


def real_mode(args):
    """真实实验: 生成 -> 改写 -> 检测。需要 transformers 与 API 改写器。"""
    from watermark.kirchenbauer import generate
    import importlib
    key = WatermarkKey(salt=args.salt)
    evader = importlib.import_module(f"evaders.{args.evader}")
    rng = random.Random(0)
    rows = [["strength", "avg_tokens", "tpr", "n_trials"]]
    prompts = [f"Write a short essay about topic number {i}." for i in range(args.n)]
    for strength in ["original"] + list(RESIDUAL):
        n_det, n_tot, toks = 0, 0, 0
        for p in prompts:
            gen = generate(p, model_name=args.model, max_new_tokens=args.max_new_tokens, key=key)
            if strength == "original":
                n_det += gen["detected"]; toks += gen["T"]
            else:
                rw = evader.rewrite(gen["text"], strength=strength) if hasattr(evader, "rewrite") else \
                    evader.paraphrase(gen["text"], strength=strength)
                ids = _tokenize_ids(rw, args.model)
                _, T, z, det = key.detect(ids)
                n_det += det; toks += T
            n_tot += 1
        rows.append([strength, toks // max(n_tot, 1), round(n_det / max(n_tot, 1), 4), n_tot])
        print(f"{strength}: TPR {n_det}/{n_tot}")
    with open(args.output, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    print(f"已写入 {args.output}")


def _tokenize_ids(text, model_name):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(model_name).encode(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true", help="无依赖模拟模式（管线验证用）")
    ap.add_argument("--model", default="gpt2")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--max-new-tokens", type=int, default=300)
    ap.add_argument("--evader", default="paraphrase")
    ap.add_argument("--salt", default="hc3-study")
    ap.add_argument("--output", default="data/watermark_decay.csv")
    args = ap.parse_args()
    if args.synthetic:
        synthetic_mode("data/demo/watermark_decay_demo.csv")
    else:
        real_mode(args)
