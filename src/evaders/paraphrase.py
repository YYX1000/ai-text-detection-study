"""S3 · 规避手段②: 自动同义改写 / paraphrase（门禁 G3-1）

操作定义: 用 LLM 做同义改写，按强度指定改写覆盖面（Krishna et al. NeurIPS 2023 的
DIPPER 属此类，其 11B 模型需申请；本实现用任意 API 模型替代，强度参数对齐
DIPPER 的 lexicall/lexical 两个维度的思想）。
强度参数:
  light : 替换约 1/4 词、小幅调整句式
  medium: 替换约一半词、重组句子顺序
  heavy : 高强度 paraphrase，仅保留段级语义（预期部分样本会被 SBERT>=0.7 过滤）
运行前提: 配置 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME
本地替代方案（无 API 时）: RADAR 官方 paraphraser 或自建 T5 paraphrase pipeline，
在 run_evaders.py 中注册后同样走统一管线。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api_client import chat, REWRITE_KEEP  # noqa: E402

PROMPTS = {
    "light": "Paraphrase the following text, replacing about one quarter of the words with "
             "synonyms and lightly adjusting phrasing. " + REWRITE_KEEP,
    "medium": "Paraphrase the following text, replacing about half of the words with synonyms "
              "and reordering sentence structures. " + REWRITE_KEEP,
    "heavy": "Aggressively paraphrase the following text: rephrase every sentence with different "
             "wording and structure, keeping only the paragraph-level meaning. " + REWRITE_KEEP,
}


def paraphrase(text, strength="medium", model=None):
    return chat(PROMPTS[strength] + "\n\n" + text, model=model)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", default=None)
    ap.add_argument("--strength", choices=list(PROMPTS), default="medium")
    args = ap.parse_args()
    text = args.text or sys.stdin.read().strip()
    print(paraphrase(text, args.strength))
