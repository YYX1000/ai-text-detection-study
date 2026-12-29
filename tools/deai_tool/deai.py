"""S5 · 「去 AI 味」写作教学辅助工具（门禁 G5-1 / G5-2）

定位（伦理设计，G5-2 硬性要求）:
  帮助写作者理解 AI 痕迹特征、规范使用并声明 AI 参与，而不是帮助隐瞒 AI 使用。
  工具输出末尾强制附带 AI 使用声明模板；面向写作教学场景。

功能:
  1. AI 痕迹可视化: 逐句 GPT-2 困惑度 / top-10 命中率 / 高频 AI 套话标注
  2. 整体 AI 相似度: 复用 S2 已拟合的 gltr_lite 逻辑回归权重（data/thresholds.json）
  3. 改写建议: 基于检测到的具体痕迹给出针对性建议（句式节奏、套话替换、具体化）
  4. AI 使用声明模板

用法:
  python3 tools/deai_tool/deai.py data/demo_tool_input.txt
  python3 tools/deai_tool/deai.py --demo          # 用样本库中一条 ChatGPT 文本演示
  echo "任意文本" | python3 tools/deai_tool/deai.py

依赖: 有 torch/transformers 时输出统计类痕迹；无依赖环境自动降级为纯词法分析（标注 degraded）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

AI_CLICHES = [
    "it is important to note", "in conclusion", "in summary", "furthermore",
    "moreover", "delve into", "in today's world", "plays a crucial role",
    "a testament to", "navigate the complexities", "it's worth noting",
    "on the other hand", "as an ai", "cannot and should not", "arguably",
    "首先", "总之", "综上所述", "值得注意的是", "在当今世界", "扮演着重要角色",
]


def split_sentences(text):
    parts = re.split(r"(?<=[.!?。！？])\s+", text.strip())
    return [p for p in parts if p]


def lexical_stats(text):
    sents = split_sentences(text)
    lens = [len(s.split()) for s in sents] or [0]
    mean_len = sum(lens) / len(lens)
    var = sum((l - mean_len) ** 2 for l in lens) / len(lens)
    cliches = [c for c in AI_CLICHES if c in text.lower()]
    return sents, mean_len, var, cliches


def lm_stats(text):
    """返回 (mean_logprob, frac_top10, frac_top100, n)；无依赖环境返回 None。"""
    try:
        from run_detector import CausalLM, GPT2_PATH
        lm = CausalLM(GPT2_PATH)
        s = lm.stats(text)
        if s is None:
            return None
        return s[1], s[2], s[3], s[0]
    except Exception as e:  # noqa: BLE001 - 降级为纯词法分析
        print(f"[degraded] 统计分析不可用（{type(e).__name__}），仅输出词法分析")
        return None


def ai_likeness(feats):
    """复用 gltr_lite 拟合权重输出 [0,1] AI 相似度，并读取校准阈值用于判读。"""
    import math
    tpath = ROOT / "data" / "thresholds.json"
    if not tpath.exists() or feats is None:
        return None, None
    entry = json.loads(tpath.read_text(encoding="utf-8")).get("gltr_lite", {})
    if "w" not in entry:
        return None, None
    mu, sd, w, b = entry["mu"], entry["sd"], entry["w"], entry["b"]
    x = [(f - m) / (d + 1e-9) for f, m, d in zip(feats, mu, sd)]
    z = sum(xi * wi for xi, wi in zip(x, w)) + b
    return 1 / (1 + math.exp(-z)), entry.get("threshold")


def suggestions(mean_lp, top10, mean_len, var, cliches):
    tips = []
    if top10 is not None and top10 > 0.72:
        tips.append(f"top-10 高概率词占比 {top10:.0%}——用词过于「安全」，多用具体名词和非常规表达")
    if mean_lp is not None and mean_lp > -2.4:
        tips.append(f"平均对数概率 {mean_lp:.2f}（困惑度约 {pow(2.718, -mean_lp):.1f}）——语言过于平滑，加入个人语感和不规则节奏")
    if var < 25 and mean_len > 12:
        tips.append(f"句长方差低（均值 {mean_len:.0f} 词）——长短句交替，打破整齐的排比结构")
    for c in cliches:
        tips.append(f"检测到高频 AI 套话「{c}」——替换为更直接的表达或删除")
    if not tips:
        tips.append("未检测到明显 AI 痕迹——如使用了 AI 工具，仍请如实声明（见下方模板）")
    return tips


DECLARATION = """\
—— AI 使用声明（本工具固定输出，G5-2 伦理设计）——
请在提交作品中如实填写并保留：
  1. 是否使用 AI 工具辅助写作： 是 / 否
  2. 使用的工具与用途（如：资料检索 / 大纲 / 润色 / 代写段落）：
  3. AI 生成内容占比估计与所涉段落：
  4. 本人确认：作品的核心观点、论证与最终表达由本人负责。
提示：隐藏 AI 使用会损害信任并可能构成学术不端；本工具帮助你理解与
改进 AI 痕迹，用于写作教学，不用于规避检测或隐瞒使用。"""


def analyze(text, quiet=False):
    sents, mean_len, var, cliches = lexical_stats(text)
    st = lm_stats(text)
    mean_lp, top10 = (None, None)
    feats = None
    if st:
        mean_lp, top10, top100, n = st
        feats = [top10, top100, mean_lp]
    score, cal_threshold = ai_likeness(feats)

    if not quiet:
        print("=" * 62)
        print("AI 痕迹分析（教学辅助用途）")
        print("=" * 62)
        if score is not None:
            flag = ""
            if cal_threshold is not None:
                flag = ("  [超过校准阈值，与 AI 文本分布一致——教学提示：核查 AI 使用声明与写作过程]"
                        if score > cal_threshold else "  [低于校准阈值，未落入 AI 文本分布]")
            else:
                flag = "  [无校准阈值可参照]"
            print(f"整体 AI 相似度（gltr_lite）: {score:.5f}（校准阈值 {cal_threshold}）{flag}")
        print(f"句数: {len(sents)} | 平均句长: {mean_len:.1f} 词 | 句长方差: {var:.0f}")
        if mean_lp is not None:
            print(f"平均对数概率: {mean_lp:.3f} | top-10 命中率: {top10:.1%}")
        print("-" * 62)
        print("逐句痕迹（前 8 句，Δ 越低越平滑）:")
        for i, s in enumerate(sents[:8]):
            print(f"  {i+1}. [{len(s.split()):3d} 词] {s[:66]}{'…' if len(s) > 66 else ''}")
        if cliches:
            print(f"高频 AI 套话: {', '.join(cliches)}")
        print("-" * 62)
        print("改写建议:")
        for t in suggestions(mean_lp, top10, mean_len, var, cliches):
            print(f"  • {t}")
        print()
        print(DECLARATION)
    return {"ai_likeness": score, "mean_lp": mean_lp, "top10": top10,
            "mean_sent_len": mean_len, "sent_len_var": var, "cliches": cliches}


def _utf8_stdout():
    """Windows 控制台默认 GBK 无法编码 • 等符号与任意输入文本，强制 UTF-8 输出。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main():
    _utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", default=None, help="文本文件路径；缺省读 stdin")
    ap.add_argument("--demo", action="store_true", help="用样本库一条 ChatGPT 文本演示")
    ap.add_argument("--demo-human", action="store_true", help="用样本库一条人类文本演示")
    args = ap.parse_args()
    if args.demo or args.demo_human:
        rows = [json.loads(l) for l in open(ROOT / "data" / "samples.jsonl", encoding="utf-8")]
        want_human = args.demo_human
        row = next(r for r in rows if (r["model"] == "human") == want_human)
        print(f"[demo] 使用样本 {row['id']}（{row['model']} / {row['genre']}）\n")
        analyze(row["text"])
        return 0
    text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    analyze(text.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
