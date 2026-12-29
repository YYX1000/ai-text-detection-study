"""S1 · 多模型 AI 样本生成（门禁 G1 多模型切片）

读取 config/prompt_templates.json，对每个「文体 × 题目」调用 OpenAI 兼容 API 生成
AI 文本，写入 data/generated/<model_slug>.jsonl。纯标准库实现。

用法（本地有 API 的环境执行）:
  export OPENAI_BASE_URL=https://api.openai.com/v1   # 或任何兼容端点
  export OPENAI_API_KEY=sk-...
  export MODEL_NAME=gpt-4o-mini                        # 或 qwen-max / claude 等
  python3 src/generate_ai_samples.py --language en --repeat 3

说明:
  - --repeat：同一题目生成次数（不同采样，扩大每文体样本量）
  - 生成的文本由 src/build_samples.py 的后续版本统一并入 samples.jsonl
    （id: gen-<model_slug>-<topic_id>-<r>，source=generated，model=<MODEL_NAME>）
  - 人类对照文本按同题目人工撰写（见 config/prompt_templates.json 的 human_side_note），
    严禁用 AI 生成人类侧样本
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "config" / "prompt_templates.json"
OUT_DIR = ROOT / "data" / "generated"

API_RETRY = 3


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def chat(prompt: str) -> str:
    base = os.environ["OPENAI_BASE_URL"].rstrip("/")
    key = os.environ["OPENAI_API_KEY"]
    model = os.environ["MODEL_NAME"]
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    last_err = None
    for _ in range(API_RETRY):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.load(resp)
            text = data["choices"][0]["message"]["content"].strip()
            if text:
                return text
        except Exception as e:  # noqa: BLE001 - 记录后重试
            last_err = e
            time.sleep(3)
    raise RuntimeError(f"API 调用失败: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--language", choices=["en", "zh"], default="en")
    ap.add_argument("--repeat", type=int, default=3, help="每题目生成次数")
    args = ap.parse_args()

    tpl = json.load(open(TEMPLATE_PATH, encoding="utf-8"))
    model = os.environ.get("MODEL_NAME")
    if not model:
        sys.exit("请先设置 MODEL_NAME 环境变量（并配置 OPENAI_BASE_URL / OPENAI_API_KEY）")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{slug(model)}-{args.language}.jsonl"
    n_ok, n_fail = 0, 0
    with open(out_path, "w", encoding="utf-8") as f:
        for genre in tpl["genres"]:
            inst = genre[f"instruction_{args.language}"]
            for topic in genre["topics"]:
                prompt = inst.replace("{topic}", topic[f"title_{args.language}"])
                for r in range(args.repeat):
                    row = {
                        "id": f"gen-{slug(model)}-{topic['id']}-{r}",
                        "pair_id": topic["id"],
                        "source": "generated",
                        "model": model,
                        "genre": genre["name"],
                        "language": args.language,
                        "text": "",
                    }
                    try:
                        row["text"] = chat(prompt)
                        row["length"] = len(row["text"])
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                        n_ok += 1
                        print(f"[OK] {genre['name']} / {topic['id']} / r{r}")
                    except Exception as e:  # noqa: BLE001
                        n_fail += 1
                        print(f"[FAIL] {genre['name']} / {topic['id']} / r{r}: {e}")
    print(f"\n完成: 成功 {n_ok} 条，失败 {n_fail} 条 -> {out_path}")
    print("后续: 由 build_samples.py 并入 samples.jsonl；人类对照按同题人工撰写")
    return 0 if n_ok else 1


if __name__ == "__main__":
    sys.exit(main())
