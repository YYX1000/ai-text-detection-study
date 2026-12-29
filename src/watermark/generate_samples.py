"""S3 · 水印样本批量生成（门禁 G3-5 真实数据）

用本地 GPT-2 + Kirchenbauer LogitsProcessor 生成带水印文本，保存 token id 供攻击实验。
用法:
  python3 src/watermark/generate_samples.py --model models/gpt2 --n 10 \
      --start-index 0 --max-new-tokens 150 --output data/watermark_samples.jsonl
（--start-index 支持 10 条一批分段执行，结果追加写入）
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from watermark.kirchenbauer import WatermarkKey, generate  # noqa: E402

PROMPTS = [
    "Write a paragraph about the history of tea.",
    "Write a paragraph about how bicycles changed cities.",
    "Write a paragraph about the ocean's role in climate.",
    "Write a paragraph about the invention of paper.",
    "Write a paragraph about why the sky is blue.",
    "Write a paragraph about coffee culture around the world.",
    "Write a paragraph about the Great Wall of China.",
    "Write a paragraph about how vaccines work.",
    "Write a paragraph about the history of jazz music.",
    "Write a paragraph about renewable energy sources.",
    "Write a paragraph about the life of bees.",
    "Write a paragraph about ancient Roman aqueducts.",
    "Write a paragraph about the printing revolution.",
    "Write a paragraph about mountain ecosystems.",
    "Write a paragraph about the science of sleep.",
    "Write a paragraph about the Silk Road.",
    "Write a paragraph about how bridges are engineered.",
    "Write a paragraph about the domestication of dogs.",
    "Write a paragraph about volcanic eruptions.",
    "Write a paragraph about the development of writing systems.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/gpt2")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--start-index", type=int, default=0)
    ap.add_argument("--max-new-tokens", type=int, default=150)
    ap.add_argument("--output", default="data/watermark_samples.jsonl")
    ap.add_argument("--salt", default="hc3-study")
    args = ap.parse_args()

    key = WatermarkKey(salt=args.salt)
    out = Path(args.output)
    with open(out, "a", encoding="utf-8") as f:
        for i in range(args.start_index, min(args.start_index + args.n, len(PROMPTS))):
            t0 = time.time()
            r = generate(PROMPTS[i], model_name=args.model,
                         max_new_tokens=args.max_new_tokens, key=key)
            row = {"index": i, "prompt": PROMPTS[i], "text": r["text"],
                   "token_ids": r["token_ids"], "n_green": r["n_green"],
                   "T": r["T"], "z": r["z"], "detected": r["detected"]}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{i}] T={r['T']} 绿词={r['n_green']} z={r['z']} 检出={r['detected']}（{time.time()-t0:.0f}s）")
    print(f"追加写入 {out}")


if __name__ == "__main__":
    main()
