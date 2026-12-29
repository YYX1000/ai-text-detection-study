"""S3 · 改写强度 vs 水印检出率衰减曲线（门禁 G3-5）
输入: CSV，列: strength(0/1/2/3 数值或轻度/中度/重度), tpr(0-1), avg_tokens(可选)
输出: figures/out/fig_watermark_decay.png
用法: python3 figures/fig_watermark_decay.py --results data/watermark_decay.csv
"""
import argparse, csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LABEL = {"original": "Original", "light": "Light", "medium": "Medium", "heavy": "Heavy"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="data/watermark_decay.csv")
    ap.add_argument("--output", default="figures/out/fig_watermark_decay.png")
    args = ap.parse_args()
    rows = list(csv.DictReader(open(args.results, encoding="utf-8")))
    if not rows: print("无数据"); return
    ORDER = {"original": 0, "0": 0, "light": 1, "1": 1, "medium": 2, "2": 2, "heavy": 3, "3": 3}
    rows = sorted(rows, key=lambda r: ORDER.get(r["strength"].strip().lower(), float(r["strength"]) if r["strength"].replace(".","",1).isdigit() else 99))
    xs, ys, toks = [], [], []
    for r in rows:
        s = r["strength"].strip().lower()
        xs.append(LABEL.get(s, s))
        ys.append(float(r["tpr"]))
        toks.append(float(r.get("avg_tokens", 0)) or None)
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(range(len(xs)), ys, "o-")
    for i, (x, y) in enumerate(zip(xs, ys)):
        lab = f"{y:.0%}" + (f"\n({int(toks[i])} tok)" if toks[i] else "")
        ax.annotate(lab, (i, y), fontsize=8, ha="center")
    ax.set_xticks(range(len(xs))); ax.set_xticklabels(xs)
    ax.set_ylim(0, 1.05); ax.set_ylabel("Watermark TPR @ z=4")
    ax.set_xlabel("Rewrite intensity"); ax.grid(alpha=0.3)
    ax.set_title("Rewrite intensity vs watermark detection rate")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
