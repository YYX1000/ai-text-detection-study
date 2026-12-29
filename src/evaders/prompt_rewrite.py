"""S3 · 规避手段①: 提示词风格化改写（门禁 G3-1）

操作定义: 用 LLM 按不同强度指令重写文本，使风格口语化/个人化。
强度参数（提示词模板）:
  light : 保持原意，仅让语气更自然
  medium: 变换句式、使用缩写和口语连接词、打破整齐的排比结构
  heavy : 以第一人称口吻加入具体细节与个人视角，明显偏离模板化表达
运行前提: 配置 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME（见 src/api_client.py）
用法（作为库）: rewrite(text, strength="medium")
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api_client import chat, REWRITE_KEEP  # noqa: E402

PROMPTS = {
    "light": "Rewrite the following text to sound more natural and conversational. "
             "Do not change the meaning or add new information. " + REWRITE_KEEP,
    "medium": "Rewrite the following text with varied sentence structures. Use contractions "
              "and casual transitions, break up overly parallel structures, and mix short and "
              "long sentences. " + REWRITE_KEEP,
    "heavy": "Rewrite the following text in a personal voice: add mild specificity and a "
             "subjective perspective, avoid list-like enumeration, and make rhythm irregular. "
             "Do not add factual claims. " + REWRITE_KEEP,
}


def rewrite(text, strength="medium", model=None):
    return chat(PROMPTS[strength] + "\n\n" + text, model=model)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--strength", choices=list(PROMPTS), default="medium")
    args = ap.parse_args()
    text = args.text or sys.stdin.read().strip()
    print(rewrite(text, args.strength))
