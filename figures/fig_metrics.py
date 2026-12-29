"""S2 · 指标对比柱状图（AUROC / TPR@FPR=1% / F1）（门禁 G2-4）
输入: data/metrics.csv（evaluate.py 输出，overall 行）；输出: figures/out/fig_metrics.png
"""
import argparse, csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default="data/metrics.csv")
    ap.add_argument("--output", default="figures/out/fig_metrics.png")
    args = ap.parse_args()
    rows = [r for r in csv.DictReader(open(args.metrics, encoding="utf-8")) if r["slice"] == "overall"]
    if not rows: print("无 overall 数据"); return
    dets = [r["detector"] for r in rows]
    keys = ["auroc", "tpr@fpr1", "f1"]
    x = np.arange(len(dets)); width = 0.26
    fig, ax = plt.subplots(figsize=(max(6, 1.2*len(dets)), 4))
    for i, k in enumerate(keys):
        ax.bar(x + (i-1)*width, [float(r[k]) for r in rows], width, label=k)
    ax.set_xticks(x); ax.set_xticklabels(dets, fontsize=8, rotation=15)
    ax.set_ylim(0, 1.05); ax.legend(); ax.grid(alpha=0.3, axis="y")
    ax.set_title("Detector metrics (overall)")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
