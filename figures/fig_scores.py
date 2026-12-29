"""S2 · 人类 vs AI 分数分布直方图（门禁 G2-4）
输入: 检测结果 CSV；输出: figures/out/fig_scores.png
"""
import argparse, csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="data/results_basic.csv")
    ap.add_argument("--output", default="figures/out/fig_scores.png")
    args = ap.parse_args()
    by = defaultdict(lambda: ([], []))
    with open(args.results, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["score"]: continue
            s = float(r["score"])
            if s != s:  # 跳过 nan
                continue
            h, a = by[r["detector"]]
            (a if int(r["label"]) else h).append(s)
    dets = sorted(d for d in by if by[d][0] or by[d][1])
    if not dets: print("无数据"); return
    fig, axes = plt.subplots(1, len(dets), figsize=(4*len(dets), 3.5), squeeze=False)
    for ax, det in zip(axes[0], dets):
        h, a = by[det]
        # 各检测器分数尺度不同（对数概率为负、概率为 0–1、比值取负），按实际范围分箱
        lo = min(min(h, default=0.0), min(a, default=0.0))
        hi = max(max(h, default=1.0), max(a, default=1.0))
        if hi <= lo:
            hi = lo + 1.0
        bins = [lo + (hi - lo) * i / 20 for i in range(21)]
        ax.hist(h, bins=bins, alpha=0.6, label=f"human ({len(h)})", density=True)
        ax.hist(a, bins=bins, alpha=0.6, label=f"AI ({len(a)})", density=True)
        ax.set_title(det, fontsize=10); ax.legend(fontsize=7)
    fig.suptitle("Score distributions: human vs AI")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
