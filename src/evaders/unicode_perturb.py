"""S3 · 规避手段⑤: Unicode 同形字/零宽字符替换（门禁 G3-1）

操作定义:
  - homoglyph 模式: 以 rate 概率把拉丁字母替换为视觉相同的西里尔/希腊同形字
    （例: a→а e→е o→о p→р c→с x→х y→у i→і j→ј s→ѕ）
    效果: 改变 tokenizer 编码从而干扰检测器；肉眼几乎不可见。
  - zwsp 模式: 以 rate 概率在字符间插入零宽字符（U+200B/C/D）
    效果: 同上；但零宽字符可被正则检出（自身可检测性见 self-test）。
  - mixed: 两者各半。
参数: rate（默认 0.05）、seed（可复现）。
用法:
  python3 src/evaders/unicode_perturb.py --self-test
  作为库: perturb(text, rate=0.05, mode="homoglyph", seed=0)

纯标准库实现（离线可用）。
"""
import argparse
import random
import re
import sys

HOMOGLYPH = {
    "a": "а", "e": "е", "o": "о", "p": "р", "c": "с",
    "x": "х", "y": "у", "i": "і", "j": "ј", "s": "ѕ",
}
ZERO_WIDTH = ["\u200b", "\u200c", "\u200d"]


def perturb(text, rate=0.05, mode="homoglyph", seed=0):
    """按 mode 替换字符。返回新文本；空串或纯非拉丁文本原样返回。"""
    rng = random.Random(seed)
    out = []
    for ch in text:
        r = rng.random()
        if mode in ("homoglyph", "mixed") and ch in HOMOGLYPH and r < rate:
            out.append(HOMOGLYPH[ch])
        elif mode in ("zwsp", "mixed") and r < rate:
            out.append(rng.choice(ZERO_WIDTH))
            out.append(ch)
        else:
            out.append(ch)
    return "".join(out)


def zwsp_count(text):
    """零宽字符可被正则检出——这是该手段的自身可检测性。"""
    return len(re.findall("[\u200b\u200c\u200d\ufeff]", text))


def homoglyph_count(orig, new):
    """统计被替换为同形字的字符数（新文本中出现西里尔/希腊同形字符）。"""
    cyr = re.findall("[аесрохуіјѕ]", new)
    return len(cyr) - sum(1 for ch in orig if ch in "аесрохуіјѕ")


def self_test():
    text = "A person can see the effect of this simple example clearly."
    new = perturb(text, rate=0.5, mode="homoglyph", seed=1)
    assert new != text, "homoglyph 替换未生效"
    assert homoglyph_count(text, new) > 0, "同形字计数异常"
    new2 = perturb(text, rate=0.5, mode="zwsp", seed=1)
    assert zwsp_count(new2) > 0, "零宽字符插入未生效"
    # 复现性
    assert perturb(text, 0.3, seed=42) == perturb(text, 0.3, seed=42)
    # 零宽可检测性（防"不可发现"的错觉）
    assert zwsp_count(text) == 0 and zwsp_count(new2) > 0
    print("原始:", text)
    print("homoglyph:", new)
    print(f"同形字替换数: {homoglyph_count(text, new)}；零宽字符数(zwsp 模式): {zwsp_count(new2)}")
    print("[PASS] unicode_perturb 自测通过（零宽字符可被正则检出——绕过成本分析素材）")


def _utf8_stdout():
    """Windows 控制台默认 GBK 无法编码西里尔同形字/零宽字符，强制 UTF-8 输出。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--rate", type=float, default=0.05)
    ap.add_argument("--mode", choices=["homoglyph", "zwsp", "mixed"], default="homoglyph")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test())
    text = sys.stdin.read().strip()
    print(perturb(text, rate=args.rate, mode=args.mode, seed=args.seed))
