"""S3 · 规避手段⑥: 多模型互改（门禁 G3-1）

操作定义: 模型 A 生成的文本交由另一个模型 B 以「轻度润色」指令改写，
利用两个模型风格分布的差异漂移检测器（分类器类最怕这类分布漂移）。
参数:
  --model / 环境变量 MODEL_NAME_2: 执行改写的第二个模型名
  strength 仅 light/medium（重度互改无意义，等价于手段②）
运行前提: OPENAI_BASE_URL / OPENAI_API_KEY + MODEL_NAME_2
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api_client import chat, REWRITE_KEEP  # noqa: E402

PROMPTS = {
    "light": "Lightly polish the following text for fluency only. Keep the wording and "
             "structure as much as possible. " + REWRITE_KEEP,
    "medium": "Improve the following text's flow and word choice in your own natural style. "
              + REWRITE_KEEP,
}


def cross_model_rewrite(text, strength="light", model=None):
    model = model or os.environ.get("MODEL_NAME_2")
    if not model:
        raise RuntimeError("需要 --model 或环境变量 MODEL_NAME_2 指定第二个模型")
    return chat(PROMPTS[strength] + "\n\n" + text, model=model)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--strength", choices=list(PROMPTS), default="light")
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    text = args.text or sys.stdin.read().strip()
    print(cross_model_rewrite(text, args.strength, args.model))
