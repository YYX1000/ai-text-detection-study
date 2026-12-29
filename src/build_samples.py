"""S1 · 构建人机配对样本库（门禁 G1）

从 HC3 英文版（data/raw/all.jsonl）构建 v1 样本库：
  1) 同一问题下 人类回答 vs ChatGPT 回答 天然配对（G1-3 配对率 100%）
  2) 长度过滤在统一的字符区间内进行，保证人机长度分布可比（G1-3 中位数差异 < 30%）
  3) 文本去重（G1-6），8:2 按问题级切分校准/测试集，配对不跨切分（G1-5）
  4) --validate 对输出文件做 schema 校验（G1-2）

用法:
  python3 src/build_samples.py            # 构建 + 输出统计
  python3 src/build_samples.py --validate # 校验已生成的两个 JSONL
纯标准库实现，无第三方依赖。
"""
import argparse
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "all.jsonl"
OUT_TEST = ROOT / "data" / "samples.jsonl"
OUT_CAL = ROOT / "data" / "calibration.jsonl"

SCHEMA = ["id", "pair_id", "source", "model", "genre", "length", "text"]

# ---- 构建参数 ----
LEN_MIN, LEN_MAX = 500, 1200          # 人机同一长度区间，保证可比（字符数）
PER_GENRE_PAIRS = 100                 # 每个文体最多保留的配对数
PER_QUESTION_PAIRS = 1                # 每个问题最多取几对答案
SPLIT_RATIO = 0.2                     # 校准集比例（按问题级切分）
SEED = 42
# open_qa 增量补充（--augment-openqa，2026-12-29）：仅放宽 open_qa 长度下限，目标 60 对（G1-1 ≥50）
OPENQA_AUG_TARGET_PAIRS = 60
OPENQA_AUG_LEN_MIN, OPENQA_AUG_LEN_MAX = 300, 1200

GENRE_MAP = {
    "reddit_eli5": "eli5_explanation",  # 科普解释（面向五岁儿童的解释说明）
    "open_qa": "open_qa",               # 开放问答
    "wiki_csai": "wiki_qa",             # 百科问答（CS/AI wiki）
    "finance": "finance_qa",            # 金融问答
    "medicine": "medicine_qa",          # 医疗问答
}


def clean(text: str) -> str:
    """轻度清洗：去首尾空白、压缩连续空行（不做词表过滤，保持原文措辞）。"""
    text = text.strip()
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def load_records(path):
    recs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("human_answers") and d.get("chatgpt_answers"):
                recs.append(d)
    return recs


def build_pair(rec, answers_seen):
    """从一个 HC3 问题记录中抽取最多 PER_QUESTION_PAIRS 对合格样本。"""
    genre = GENRE_MAP.get(rec.get("source", ""), None)
    if genre is None:
        return None
    pairs = []
    for i in range(min(PER_QUESTION_PAIRS, len(rec["human_answers"]), len(rec["chatgpt_answers"]))):
        h, c = clean(rec["human_answers"][i]), clean(rec["chatgpt_answers"][i])
        if not (LEN_MIN <= len(h) <= LEN_MAX and LEN_MIN <= len(c) <= LEN_MAX):
            continue
        if md5(h) in answers_seen or md5(c) in answers_seen:  # 跨记录去重（同一回答可能在多问题出现）
            continue
        pairs.append((h, c))
    if not pairs:
        return None
    idx = rec.get("index")
    if idx is None or idx == "":
        idx = "q" + md5(rec.get("question", ""))[:12]  # index 缺失时用问题哈希兜底，保证 pair_id 唯一
    return {
        "pair_id": f"hc3-{idx}",
        "genre": genre,
        "pairs": pairs,
    }


def augment_openqa():
    """增量补充 open_qa 配对（G1-1：每文体每侧 ≥50 条）。

    v1 统一按 500–1200 字符过滤时 open_qa 仅 16 对：HC3 的 open_qa 人类回答中位数只有
    158 字符（ChatGPT 回答中位数 630），500 下限把候选几乎筛光。本模式仅放宽 open_qa
    的长度窗口到 [OPENQA_AUG_LEN_MIN, OPENQA_AUG_LEN_MAX]，且**只追加**：
    已有样本的 id 与切分保持不变（不重跑既有实验），新增配对按 pair_id 的 SHA-256 哈希
    确定性 8:2 切分（配对不跨切分），并与既有样本按回答 md5 去重。
    """
    def _read(path):
        with open(path, encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]

    test_rows, cal_rows = _read(OUT_TEST), _read(OUT_CAL)
    seen = {md5(r["text"]) for r in test_rows + cal_rows}
    seen_pairs = {r["pair_id"] for r in test_rows + cal_rows}
    n_have = len({r["pair_id"] for r in test_rows + cal_rows if r["genre"] == "open_qa"})
    need = OPENQA_AUG_TARGET_PAIRS - n_have
    print(f"open_qa 现有 {n_have} 对，目标 {OPENQA_AUG_TARGET_PAIRS} 对，需补充 {need} 对")
    if need <= 0:
        print("无需补充"); return 0

    added_test, added_cal = [], []
    for rec in load_records(RAW_PATH):
        if need <= 0:
            break
        if rec.get("source") != "open_qa":
            continue
        h, c = clean(rec["human_answers"][0]), clean(rec["chatgpt_answers"][0])
        if not (OPENQA_AUG_LEN_MIN <= len(h) <= OPENQA_AUG_LEN_MAX
                and OPENQA_AUG_LEN_MIN <= len(c) <= OPENQA_AUG_LEN_MAX):
            continue
        if md5(h) in seen or md5(c) in seen:
            continue
        idx = rec.get("index")
        if idx is None or idx == "":
            idx = "q" + md5(rec.get("question", ""))[:12]
        pair_id = f"hc3-{idx}"
        if pair_id in seen_pairs:
            continue
        seen.update([md5(h), md5(c)])
        seen_pairs.add(pair_id)
        pair = {"pair_id": pair_id, "genre": "open_qa", "pairs": [(h, c)]}
        in_cal = int(hashlib.sha256(pair_id.encode()).hexdigest()[:8], 16) / 2**32 < SPLIT_RATIO
        bucket = added_cal if in_cal else added_test
        base = f"{pair_id}-0"
        bucket.append(make_row(f"{base}-h", pair, "human", h))
        bucket.append(make_row(f"{base}-c", pair, "chatgpt-gpt-3.5", c))
        need -= 1

    if need > 0:
        print(f"[WARN] 合格候选不足，仍缺 {need} 对")
    write_jsonl(OUT_TEST, test_rows + added_test)
    write_jsonl(OUT_CAL, cal_rows + added_cal)
    all_rows = test_rows + cal_rows + added_test + added_cal
    h_len = [r["length"] for r in all_rows if r["model"] == "human"]
    c_len = [r["length"] for r in all_rows if r["model"] != "human"]
    mh, mc = statistics.median(h_len), statistics.median(c_len)
    diff = abs(mh - mc) / max(mh, mc) * 100
    print(f"新增: 测试 {len(added_test)} 条 / 校准 {len(added_cal)} 条（{len(added_test)//2 + len(added_cal)//2} 对）")
    print(f"总计: 测试 {len(test_rows)+len(added_test)} 条 / 校准 {len(cal_rows)+len(added_cal)} 条；"
          f"open_qa 共 {n_have + (len(added_test)+len(added_cal))//2} 对")
    print(f"整体长度中位数: human {int(mh)} vs chatgpt {int(mc)}，差异 {diff:.1f}%（G1-3-2 要求 < 30%）")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--augment-openqa", action="store_true", help="仅追加 open_qa 配对到现有样本库（保持已有 id/切分不变）")
    args = ap.parse_args()
    if args.validate:
        return validate()
    if args.augment_openqa:
        return augment_openqa()

    recs = load_records(RAW_PATH)
    print(f"原始问题记录: {len(recs)} 条；长度过滤/去重淘汰: {skipped_len} 条（G1-6 清洗记录）")

    rng = random.Random(SEED)
    answers_seen = set()
    pair_ids_seen = set()
    by_genre = {}
    skipped_len = 0
    for rec in recs:
        if all(len(by_genre.get(GENRE_MAP.get(s, ""), [])) >= PER_GENRE_PAIRS
               for s in [rec.get("source", "")]):
            continue
        pair = build_pair(rec, answers_seen)
        if pair is None:
            skipped_len += 1
            continue
        if len(by_genre.get(pair["genre"], [])) >= PER_GENRE_PAIRS:
            continue
        if pair["pair_id"] in pair_ids_seen:  # 问题哈希碰撞或重复记录保护
            continue
        pair_ids_seen.add(pair["pair_id"])
        for h, c in pair["pairs"]:
            answers_seen.add(md5(h))
            answers_seen.add(md5(c))
        by_genre.setdefault(pair["genre"], []).append(pair)

    # 按问题级 8:2 切分（配对永不跨切分）
    test_rows, cal_rows = [], []
    for genre, pairs in by_genre.items():
        shuffled = pairs[:]
        rng.shuffle(shuffled)
        n_cal = round(len(shuffled) * SPLIT_RATIO)
        for j, pair in enumerate(shuffled):
            bucket = cal_rows if j < n_cal else test_rows
            for k, (h, c) in enumerate(pair["pairs"]):
                base = f"{pair['pair_id']}-{k}"
                bucket.append(make_row(f"{base}-h", pair, "human", h))
                bucket.append(make_row(f"{base}-c", pair, "chatgpt-gpt-3.5", c))

    write_jsonl(OUT_TEST, test_rows)
    write_jsonl(OUT_CAL, cal_rows)

    # ---- 统计（门禁 G1 证据） ----
    total = len(test_rows) + len(cal_rows)
    print(f"\n切分: 测试集 {len(test_rows)} 条 / 校准集 {len(cal_rows)} 条（问题级切分）")
    print(f"总样本数: {total}（G1-1 要求 >= 500）")
    print(f"配对率: 100%（同题人机一一对应；G1-3-1）")
    stats = {}
    for rows in (test_rows, cal_rows):
        for r in rows:
            key = (r["genre"], r["model"])
            stats.setdefault(key, []).append(r["length"])
    print("\n文体 × 模型统计（条数 / 长度中位数）:")
    for (genre, model), lens in sorted(stats.items()):
        print(f"  {genre:18s} {model:16s} {len(lens):4d} 条  中位 {int(statistics.median(lens))} 字符")
    h_all = [l for (g, m), ls in stats.items() for l in ls if m == "human"]
    c_all = [l for (g, m), ls in stats.items() for l in ls if m != "human"]
    mh, mc = statistics.median(h_all), statistics.median(c_all)
    diff = abs(mh - mc) / max(mh, mc) * 100
    print(f"\n整体长度中位数: human {int(mh)} vs chatgpt {int(mc)} 字符，差异 {diff:.1f}%（G1-3-2 要求 < 30%）")
    print("PASS" if diff < 30 and total >= 500 else "需调整参数")


def make_row(rid, pair, model, text):
    return {
        "id": rid,
        "pair_id": pair["pair_id"],
        "source": "hc3",
        "model": model,
        "genre": pair["genre"],
        "length": len(text),
        "text": text,
    }


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def validate():
    ok = True
    ids = set()
    pair_by_file = []
    for path in (OUT_TEST, OUT_CAL):
        rows = []
        with open(path, encoding="utf-8") as f:
            for ln, line in enumerate(f, 1):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    print(f"[FAIL] {path.name} 第 {ln} 行 JSON 解析失败"); ok = False; continue
                missing = [k for k in SCHEMA if k not in r]
                if missing:
                    print(f"[FAIL] {path.name} 第 {ln} 行缺字段 {missing}"); ok = False
                if not isinstance(r.get("length"), int) or r.get("length") != len(r.get("text", "")):
                    print(f"[FAIL] {path.name} 第 {ln} 行 length 与实际不符"); ok = False
                if r["id"] in ids:
                    print(f"[FAIL] id 重复: {r['id']}"); ok = False
                ids.add(r["id"])
                rows.append(r)
        pair_by_file.append({r["pair_id"] for r in rows})
    leaked = pair_by_file[0] & pair_by_file[1]
    if leaked:
        print(f"[FAIL] 校准/测试集配对泄漏 {len(leaked)} 个（G1-5）"); ok = False
    print("[PASS] schema / id 唯一性 / 切分隔离 校验通过" if ok else "[FAIL] 存在以上问题")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
