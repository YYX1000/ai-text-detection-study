"""S3 · 各规避手段削弱效果分组柱状图（TPR@阈值 规避前后对比）（门禁 G3-6）
输入: --baseline / --evaded 结果 CSV + --thresholds data/thresholds.json
输出: figures/out/fig_evade_bar.png
"""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def tpr(path, tau, need_evader):
    by = defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["score"] or not tau.get(r["detector"]): continue
            key = (r["detector"], r.get("evader", "")) if need_evader else (r["detector"], "")
            by[key].append((float(r["score"]), int(r["label"])))
    out = {}
    for key, pairs in by.items():
        pos = [s for s, l in pairs if l == 1]
        if pos: out[key] = sum(1 for s in pos if s > tau[key[0]]) / len(pos)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default="data/results_basic.csv")
    ap.add_argument("--evaded", default="data/results_evaded.csv")
    ap.add_argument("--thresholds", default="data/thresholds.json")
    ap.add_argument("--output", default="figures/out/fig_evade_bar.png")
    args = ap.parse_args()
    tau = {d: e.get("threshold") for d, e in json.load(open(args.thresholds, encoding="utf-8")).items()}
    base = tpr(args.baseline, tau, False)
    eva = tpr(args.evaded, tau, True)
    evaders = sorted({k[1] for k in eva if k[1]})
    dets = sorted({k[0] for k in base})
    if not evaders: print("缺少 evader 数据"); return
    x = np.arange(len(dets)); width = 0.8/len(evaders)
    fig, ax = plt.subplots(figsize=(max(6, 1.4*len(dets)), 4))
    for i, e in enumerate(evaders):
        vals = [eva.get((d, e), 0) for d in dets]
        ax.bar(x + (i-(len(evaders)-1)/2)*width, vals, width, label=e)
    ax.set_xticks(x); ax.set_xticklabels(dets, fontsize=8, rotation=15)
    ax.set_ylabel("TPR @ calibrated threshold"); ax.set_ylim(0, 1.05)
    ax.legend(fontsize=7); ax.grid(alpha=0.3, axis="y")
    ax.set_title("TPR after evasion vs baseline threshold")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
