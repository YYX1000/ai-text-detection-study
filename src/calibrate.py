"""S2 · 阈值校准（门禁 G2-2：阈值只来自校准集，测试集禁止参与调参）

输入：校准集的检测结果 CSV（由 run_detector.py 对 data/calibration.jsonl 生成）
输出：data/thresholds.json —— 各检测器在 FPR<=1% 下的判定阈值

用法:
  # 1. 先对校准集跑检测
  python3 src/run_detector.py --detectors demo \
      --input data/calibration.jsonl --output data/demo/results_cal_demo.csv
  # 2. 校准阈值
  python3 src/calibrate.py --results data/demo/results_cal_demo.csv [--fpr 0.01]

纯标准库实现。若 thresholds.json 已有 gltr_lite 权重（由 run_detector 写入），校准会保留。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS_PATH = ROOT / "data" / "thresholds.json"


def read_results(path):
    """返回 {detector: [(score, label), ...]}"""
    import csv
    by_det = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["score"] in ("", None):
                continue
            by_det.setdefault(row["detector"], []).append((float(row["score"]), int(row["label"])))
    return by_det


def threshold_at_fpr(human_scores, fpr):
    """取 FPR<=fpr 的阈值（分数越高越判为 AI，判定规则为 score > tau）。

    对 human 分数升序排列，k = n-1-floor(fpr*n)，阈值取第 k 个，
    使严格大于阈值的人类样本数 <= floor(fpr*n)。human 样本过少时给出警告。
    """
    n = len(human_scores)
    if n == 0:
        return None
    asc = sorted(human_scores)
    k = max(0, min(n - 1, n - 1 - int(fpr * n)))
    return asc[k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, help="校准集检测结果 CSV")
    ap.add_argument("--fpr", type=float, default=0.01, help="目标误报率（默认 0.01）")
    args = ap.parse_args()

    by_det = read_results(args.results)
    if not by_det:
        print("结果文件为空，无法校准")
        return 1

    data = {}
    if THRESHOLDS_PATH.exists():
        data = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))

    print(f"目标 FPR = {args.fpr}")
    for det, pairs in sorted(by_det.items()):
        human = [s for s, l in pairs if l == 0]
        ai = [s for s, l in pairs if l == 1]
        tau = threshold_at_fpr(human, args.fpr)
        if tau is None:
            print(f"[{det}] 校准集无人类样本，跳过")
            continue
        tpr = sum(1 for s in ai if s > tau) / max(len(ai), 1)
        warn = "" if len(human) >= 100 else f"（警告：human 仅 {len(human)} 条，阈值不稳定）"
        entry = {"threshold": tau, "fpr_target": args.fpr, "n_human": len(human), "n_ai": len(ai),
                 "calibrated_tpr_at_threshold": round(tpr, 4)}
        if isinstance(data.get(det), dict) and "w" in data[det]:  # 保留 gltr_lite 权重
            entry.update({k: data[det][k] for k in ("w", "b", "mu", "sd") if k in data[det]})
        data[det] = entry
        print(f"[{det}] 阈值 {tau:.4f}，校准集 TPR {tpr:.1%}（human {len(human)} / ai {len(ai)}）{warn}")

    THRESHOLDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    THRESHOLDS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n已写入 {THRESHOLDS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
