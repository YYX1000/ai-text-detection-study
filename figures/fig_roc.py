"""S2 · ROC 曲线叠加图（门禁 G2-4）
输入: 检测结果 CSV；输出: figures/out/fig_roc.png
用法: python3 figures/fig_roc.py --results data/results_basic.csv
"""
import argparse, csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def roc_points(pairs):
    pairs = sorted(pairs, key=lambda x: -x[0])
    pos = sum(l for _, l in pairs); neg = len(pairs) - pos
    if not pos or not neg: return None
    tp = fp = 0; pts = [(0,0)]
    for s, l in pairs:
        if l: tp += 1
        else: fp += 1
        pts.append((fp/neg, tp/pos))
    return pts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="data/results_basic.csv")
    ap.add_argument("--output", default="figures/out/fig_roc.png")
    args = ap.parse_args()
    by = defaultdict(list)
    with open(args.results, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["score"]: by[r["detector"]].append((float(r["score"]), int(r["label"])))
    fig, ax = plt.subplots(figsize=(6, 5))
    for det, pairs in sorted(by.items()):
        pts = roc_points(pairs)
        if not pts: continue
        xs, ys = zip(*pts)
        ax.plot(xs, ys, label=f"{det} (n={len(pairs)})")
    ax.plot([0, 1], [0, 1], "k--", lw=0.8)
    ax.set_xlabel("False Positive Rate"); ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC curves"); ax.legend(fontsize=8); ax.grid(alpha=0.3)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
