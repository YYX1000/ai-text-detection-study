"""S3 · 规避手段③: 回译（门禁 G3-1）

操作定义: 文本经往返两次机器翻译回原语言。
强度参数（往返路径，弱→强）:
  light : 英文 en→es→en（近亲语言，改动小）
  medium: 英文 en→fr→en / 中文 zh→en→zh
  heavy : 英文 en→de→ja→en（多跳，改动大，可能触发语义过滤）
运行前提: 配置 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME
本地替代方案: MarianMT（Helsinki-NLP/marian-mt-*）可离线执行同样流程，
在 run_evaders.py 注册即可。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api_client import chat  # noqa: E402

PATHS = {
    "light": ["en", "es", "en"],
    "medium": ["en", "fr", "en"],
    "heavy": ["en", "de", "ja", "en"],
}
ZH_PATHS = {
    "light": ["zh", "en", "zh"],
    "medium": ["zh", "ja", "zh"],
    "heavy": ["zh", "fr", "de", "zh"],
}

LANG_NAME = {"en": "English", "es": "Spanish", "fr": "French",
             "de": "German", "ja": "Japanese", "zh": "Chinese"}


def _translate(text, src, dst, model=None):
    prompt = f"Translate the following text from {LANG_NAME[src]} to {LANG_NAME[dst]}. Output only the translation.\n\n{text}"
    return chat(prompt, model=model)


def backtranslate(text, strength="medium", lang="en", model=None):
    path = (ZH_PATHS if lang.startswith("zh") else PATHS)[strength]
    cur = text
    for src, dst in zip(path, path[1:]):
        cur = _translate(cur, src, dst, model=model)
    return cur


def detect_language(text):
    for ch in text:
        if "\u4e00" <= ch <= "\u9fff":
            return "zh"
    return "en"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--strength", choices=list(PATHS), default="medium")
    args = ap.parse_args()
    text = args.text or sys.stdin.read().strip()
    print(backtranslate(text, args.strength, detect_language(text)))
