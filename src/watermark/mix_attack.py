"""S3 · 水印混排攻击实验（门禁 G3-5 真实数据）

攻击面: copy-paste 混排（ICLR 2024 Reliability 论文证明其比 paraphrase 更有效）——
把带水印文本与人类文本按比例拼接，测水印检出率随「水印内容占比」的衰减。
同时输出人类文本的 z 分数分布（水印检测的误报基线）。

用法:
  python3 src/watermark/mix_attack.py \
      --samples data/watermark_samples.jsonl --humans data/calibration.jsonl \
      --ratios 1.0,0.75,0.5,0.25 --output data/watermark_decay.csv

输出 CSV: strength(占比标签), avg_tokens, tpr, n_trials, human_fpr（附注）
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from watermark.kirchenbauer import WatermarkKey  # noqa: E402

LABELS = {1.0: "original", 0.75: "75% mix", 0.5: "50% mix", 0.25: "25% mix"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", default="data/watermark_samples.jsonl")
    ap.add_argument("--humans", default="data/calibration.jsonl")
    ap.add_argument("--ratios", default="1.0,0.75,0.5,0.25")
    ap.add_argument("--model", default="models/gpt2", help="仅用于 tokenize 人类文本")
    ap.add_argument("--salt", default="hc3-study")
    ap.add_argument("--n-trials", type=int, default=20, help="每个样本混排的随机重复次数")
    ap.add_argument("--output", default="data/watermark_decay.csv")
    args = ap.parse_args()

    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(args.model)
    key = WatermarkKey(salt=args.salt)
    rng = random.Random(42)

    wm = [json.loads(l) for l in open(args.samples, encoding="utf-8") if l.strip()]
    humans = []
    for l in open(args.humans, encoding="utf-8"):
        r = json.loads(l)
        if str(r.get("model", "")).lower() == "human":
            humans.append(r["text"])
    humans = humans[: len(wm)]
    if not wm or not humans:
        print("缺少水印样本或人类文本"); return 1

    ratios = [float(x) for x in args.ratios.split(",")]
    rows = [["strength", "avg_tokens", "tpr", "n_trials"]]
    for ratio in ratios:
        n_det, n_tot, tok_count = 0, 0, 0
        for w, h in zip(wm, humans):
            for _ in range(args.n_trials):
                if ratio == 1.0:
                    ids = w["token_ids"]
                else:
                    # 按比例交替拼接: 水印段 / 人类段各切成 4 段交错
                    w_ids, h_ids = w["token_ids"], tok.encode(h)
                    seg_w = max(1, int(len(w_ids) * ratio / 4))
                    seg_h = max(1, int(len(h_ids) * (1 - ratio) / 4 + 1))
                    ids = []
                    for k in range(4):
                        ids.extend(w_ids[k * seg_w:(k + 1) * seg_w] or w_ids[:seg_w])
                        if ratio < 1.0:
                            ids.extend(h_ids[k * seg_h:(k + 1) * seg_h] or h_ids[:seg_h])
                n_green, T, z, det = key.detect(ids)
                n_det += det; n_tot += 1; tok_count += T
        tpr = n_det / n_tot
        label = LABELS.get(ratio, f"{int(ratio*100)}% mix")
        rows.append([label, tok_count // n_tot, round(tpr, 4), n_tot])
        print(f"{label:10s}: TPR@z=4 {tpr:.1%}（{n_tot} 次试验，平均 {tok_count//n_tot} token）")

    # 误报基线: 纯人类文本的 z 分布
    z_humans = []
    for h in humans:
        _, T, z, _ = key.detect(tok.encode(h))
        z_humans.append(z)
    n_fp = sum(1 for z in z_humans if z > 4.0)
    print(f"误报基线: 人类文本 {len(z_humans)} 条，z 范围 [{min(z_humans):.2f}, {max(z_humans):.2f}]，"
          f"z>4 误报 {n_fp}/{len(z_humans)}")

    with open(args.output, "w", newline="", encoding="utf-8") as f:
        import csv
        csv.writer(f).writerows(rows)
    print(f"已写入 {args.output}")


if __name__ == "__main__":
    sys.exit(main())
