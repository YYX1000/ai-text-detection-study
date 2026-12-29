"""S3 · 批量执行规避实验（门禁 G3-2 语义过滤 / G3-3 配对可追溯）

流程:
  1) 读取样本库中 AI 文本子集（label=1）
  2) 逐条应用规避手段（API 类手段在无密钥时自动跳过并提示）
  3) 语义有效性过滤: SBERT 相似度 >= 阈值(默认 0.7)；
     无 sentence-transformers 时降级 difflib 近似比（sim_method 标注 fallback，正式实验必须用 SBERT）
  4) 输出 evaded_pairs.jsonl：每行含规避前后文本、原始 id 可追溯（G1/G3 配对链）
用法:
  python3 src/evaders/run_evaders.py --input data/samples.jsonl \
      --output data/evaded_pairs.jsonl --evaders unicode --strengths light,medium,heavy --limit 100
  # 有 API 环境时: --evaders unicode,prompt_rewrite,paraphrase,backtranslate,cross_model_rewrite
"""
import argparse
import difflib
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

OUTPUT_FIELDS = ["id", "orig_id", "evader", "strength", "orig_text", "new_text",
                 "sim", "sim_method", "passed"]


class SimFilter:
    def __init__(self, threshold=0.7):
        self.threshold = threshold
        self.method = "fallback: difflib"
        self._model = None
        try:
            from sentence_transformers import SentenceTransformer  # 优先 SBERT
            self._model = SentenceTransformer("paraphrase-MiniLM-L6-v2")
            self.method = "sbert: paraphrase-MiniLM-L6-v2"
        except Exception:  # noqa: BLE001 - 离线环境降级（正式实验必须 SBERT，见 G3-2）
            pass

    def sim(self, a, b):
        if self._model is not None:
            import numpy as np
            v = self._model.encode([a, b])
            return float(np.dot(v[0], v[1]) / (np.linalg.norm(v[0]) * np.linalg.norm(v[1]) + 1e-9))
        return difflib.SequenceMatcher(None, a, b).ratio()


EVADER_MODULES = {
    "unicode": "evaders.unicode_perturb",
    "prompt_rewrite": "evaders.prompt_rewrite",
    "paraphrase": "evaders.paraphrase",
    "backtranslate": "evaders.backtranslate",
    "cross_model_rewrite": "evaders.cross_model_rewrite",
}
API_EVADERS = {"prompt_rewrite", "paraphrase", "backtranslate", "cross_model_rewrite"}
# 结构性扰动手段：语义按构造不变，豁免相似度过滤（字符级相似度会把不可见扰动误判为改写）
NO_SIM_EVADERS = {"unicode"}


def apply_evader(name, text, strength, seed):
    mod = importlib.import_module(EVADER_MODULES[name])
    if name == "unicode":
        rate = {"light": 0.02, "medium": 0.05, "heavy": 0.10}[strength]
        mode = {"light": "homoglyph", "medium": "homoglyph", "heavy": "mixed"}[strength]
        return mod.perturb(text, rate=rate, mode=mode, seed=seed)
    if name == "backtranslate":
        return mod.backtranslate(text, strength=strength, lang=mod.detect_language(text))
    return getattr(mod, "rewrite" if name == "prompt_rewrite" else
                   ("paraphrase" if name == "paraphrase" else "cross_model_rewrite"))(text, strength=strength)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/samples.jsonl")
    ap.add_argument("--output", default="data/evaded_pairs.jsonl")
    ap.add_argument("--evaders", default="unicode")
    ap.add_argument("--strengths", default="light,medium,heavy")
    ap.add_argument("--limit", type=int, default=0, help="最多处理多少条 AI 样本")
    ap.add_argument("--sim-threshold", type=float, default=0.7)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(args.input, encoding="utf-8") if l.strip()]
    ai_rows = [r for r in rows if str(r.get("model", "")).lower() != "human"]
    if args.limit:
        ai_rows = ai_rows[: args.limit]
    evaders = [e.strip() for e in args.evaders.split(",") if e.strip()]
    strengths = [s.strip() for s in args.strengths.split(",") if s.strip()]
    sim_filter = SimFilter(args.sim_threshold)

    from api_client import api_ready
    api_ok = api_ready()
    skipped_api = [e for e in evaders if e in API_EVADERS and not api_ok]
    active = [e for e in evaders if e not in skipped_api]
    if skipped_api:
        print(f"[跳过] 未配置 API 密钥: {', '.join(skipped_api)}（配置 OPENAI_* 环境变量后可用）")
    if not active:
        print("无可用规避手段"); return 1

    n_out, n_drop = 0, 0
    with open(args.output, "w", encoding="utf-8") as f:
        for r in ai_rows:
            for evader in active:
                for strength in strengths:
                    try:
                        new_text = apply_evader(evader, r["text"], strength, seed=hash(r["id"]) & 0xFFFF)
                    except Exception as e:  # noqa: BLE001
                        print(f"  [失败] {r['id']} {evader}/{strength}: {e}")
                        continue
                    s = sim_filter.sim(r["text"], new_text)
                    if evader in NO_SIM_EVADERS:
                        passed = True  # 结构性扰动：语义按构造不变（G3-2 过滤仅针对改写类手段）
                        sim_note = sim_filter.method + "; exempt(structural)"
                    else:
                        passed = s >= args.sim_threshold
                        sim_note = sim_filter.method
                    row = {
                        "id": f"{r['id']}|{evader}|{strength}",
                        "orig_id": r["id"],
                        "evader": evader,
                        "strength": strength,
                        "orig_text": r["text"],
                        "new_text": new_text,
                        "sim": round(s, 4),
                        "sim_method": sim_note,
                        "passed": passed,
                        # 检测管线需要的元数据（--carry 不必再传）
                        "model": r.get("model", ""),
                        "genre": r.get("genre", ""),
                    }
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    n_out += 1
                    n_drop += (not passed)
                    if not passed:
                        print(f"  [过滤] {r['id']} {evader}/{strength} sim={s:.2f} < {args.sim_threshold}")
    print(f"\n输出 {n_out} 条配对到 {args.output}；被语义过滤 {n_drop} 条（sim_method={sim_filter.method}）")
    print("后续: python3 src/run_detector.py --input <output> --text-field new_text --carry evader,strength --output data/results_evaded.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
