"""S3 · 规避手段 × 检测器 削弱程度热力图（AUROC 下降幅度）（门禁 G3-6）
输入: --baseline 基线结果 CSV，--evaded 规避后结果 CSV（含 evader 列）
输出: figures/out/fig_heatmap.png
用法: python3 figures/fig_heatmap.py --baseline data/results_basic.csv --evaded data/results_evaded.csv
"""
import argparse, csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from evaluate import auroc  # 复用 AUROC 实现

def read(path, need_evader):
    by = defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["score"]: continue
            key = (r["detector"], r.get("evader", "")) if need_evader else (r["detector"], "")
            by[key].append((float(r["score"]), int(r["label"])))
    return by

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default="data/results_basic.csv")
    ap.add_argument("--evaded", default="data/results_evaded.csv")
    ap.add_argument("--output", default="figures/out/fig_heatmap.png")
    args = ap.parse_args()
    base = read(args.baseline, False)
    eva = read(args.evaded, True)
    evaders = sorted({k[1] for k in eva if k[1]})
    dets = sorted({k[0] for k in base})
    if not evaders or not dets: print("缺少 evader 或 baseline 数据"); return
    m = np.full((len(evaders), len(dets)), np.nan)
    for i, e in enumerate(evaders):
        for j, d in enumerate(dets):
            base_pairs = base.get((d, ""), [])
            humans = [p for p in base_pairs if p[1] == 0]
            a0 = auroc(base_pairs)
            # 规避集只有 AI 文本：AUROC 需并上基线人类样本才可计算
            a1 = auroc(eva.get((d, e), []) + humans)
            if a0 == a0 and a1 == a1:
                m[i, j] = a0 - a1  # AUROC 下降幅度（越大被削弱越狠）
    if np.isnan(m).all():
        print("无有效数据可绘制热力图"); return
    fig, ax = plt.subplots(figsize=(max(5, 0.9*len(dets)+2), 0.8*len(evaders)+2))
    im = ax.imshow(m, cmap="OrRd", vmin=0, vmax=max(0.3, np.nanmax(m)))
    ax.set_xticks(range(len(dets))); ax.set_xticklabels(dets, rotation=20, fontsize=8)
    ax.set_yticks(range(len(evaders))); ax.set_yticklabels(evaders, fontsize=8)
    for i in range(len(evaders)):
        for j in range(len(dets)):
            if m[i, j] == m[i, j]:
                ax.text(j, i, f"{m[i,j]:.3f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, label="AUROC drop (baseline - evaded)")
    ax.set_title("Evasion effectiveness heatmap")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(args.output, dpi=150)
    print("saved", args.output)

if __name__ == "__main__":
    main()
