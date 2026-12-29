"""S2 · 指标评测（门禁 G2-3）

读取检测结果 CSV 与 thresholds.json，输出：
  - 总体指标：AUROC、TPR@FPR=1%（用校准阈值）、Precision/Recall/F1
  - 切片指标：文体 × 模型 × 长度分桶
  - data/metrics.csv（每行一个 detector×slice 组合）

用法:
  python3 src/evaluate.py --results data/results_basic.csv [--thresholds data/thresholds.json]

纯标准库实现（AUROC 用秩法，处理并列平均秩）。
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def auroc(pairs):
    """秩法 AUROC：pairs = [(score, label)]，label 1=AI。处理并列取平均秩。"""
    pos = [s for s, l in pairs if l == 1]
    neg = [s for s, l in pairs if l == 0]
    if not pos or not neg:
        return float("nan")
    ranked = sorted(pairs, key=lambda x: x[0])
    # 平均秩（并列取均值）
    ranks = [0.0] * len(ranked)
    i = 0
    while i < len(ranked):
        j = i
        while j + 1 < len(ranked) and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        avg_rank = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[k] = avg_rank
        i = j + 1
    rank_pos = sum(r for r, (_, l) in zip(ranks, ranked) if l == 1)
    n1, n0 = len(pos), len(neg)
    return (rank_pos - n1 * (n1 + 1) / 2) / (n1 * n0)


def pr_f1(pairs, tau):
    tp = sum(1 for s, l in pairs if l == 1 and s > tau)
    fp = sum(1 for s, l in pairs if l == 0 and s > tau)
    fn = sum(1 for s, l in pairs if l == 1 and s <= tau)
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if prec + rec and prec == prec and rec == rec else float("nan")
    return prec, rec, f1


def tpr_at_threshold(pairs, tau):
    pos = [s for s, l in pairs if l == 1]
    if not pos:
        return float("nan")
    return sum(1 for s in pos if s > tau) / len(pos)


def length_bucket(n):
    if n < 700:
        return "short(<700)"
    if n <= 1000:
        return "mid(700-1000)"
    return "long(>1000)"


def slice_key(row, key):
    if key == "overall":
        return "ALL"
    if key == "genre":
        return row.get("genre", "unknown")
    if key == "model":
        return row.get("model", "unknown")
    if key == "length":
        return length_bucket(int(row["length"]) if row.get("length") else 0)
    return "ALL"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(ROOT / "data" / "results_basic.csv"))
    ap.add_argument("--thresholds", default=str(ROOT / "data" / "thresholds.json"))
    ap.add_argument("--output", default=str(ROOT / "data" / "metrics.csv"))
    ap.add_argument("--slices", default="overall,genre,model,length")
    args = ap.parse_args()

    thresholds = {}
    tpath = Path(args.thresholds)
    if tpath.exists():
        thresholds = json.loads(tpath.read_text(encoding="utf-8"))

    rows = []
    with open(args.results, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["score"] not in ("", None):
                row["score"] = float(row["score"])
                row["label"] = int(row["label"])
                rows.append(row)
    if not rows:
        print("结果文件为空")
        return 1

    by = defaultdict(list)  # (detector, slice_key, slice_val) -> [(score,label)]
    slice_keys = [s.strip() for s in args.slices.split(",") if s.strip()]
    for r in rows:
        for sk in slice_keys:
            by[(r["detector"], sk, slice_key(r, sk))].append((r["score"], r["label"]))

    out_rows = [["detector", "slice", "value", "n", "auroc", "tpr@fpr1", "precision", "recall", "f1", "threshold"]]
    with open(args.output, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(out_rows[0])
        for (det, sk, val), pairs in sorted(by.items()):
            entry = thresholds.get(det, {})
            tau = entry.get("threshold")
            tau_flag = "calibrated"
            if tau is None:
                # 未校准：退化用结果集自身 FPR=1% 阈值，仅供建模参考（正式结果必须用校准阈值，G2-2）
                neg = sorted(s for s, l in pairs if l == 0)
                if neg:
                    k = max(0, min(len(neg) - 1, len(neg) - 1 - int(0.01 * len(neg))))
                    tau = neg[k]
                else:
                    tau = 0.5
                tau_flag = "uncalibrated(仅参考)"
            a = auroc(pairs)
            tpr = tpr_at_threshold(pairs, tau)
            prec, rec, f1 = pr_f1(pairs, tau)
            w.writerow([det, sk, val, len(pairs), f"{a:.4f}", f"{tpr:.4f}",
                        f"{prec:.4f}", f"{rec:.4f}", f"{f1:.4f}", f"{tau:.4f}|{tau_flag}"])
            if sk == "overall":
                print(f"[{det}] AUROC {a:.4f} | TPR@FPR1% {tpr:.1%} | P {prec:.3f} R {rec:.3f} F1 {f1:.3f} | 阈值 {tau_flag}")
    print(f"\n切片明细已写入 {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
