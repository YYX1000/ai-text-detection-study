"""S2 · 统一检测接口（门禁 G2-1：全部检测器走同一管线，逐条出分，无静默失败）

支持的检测器（--detectors 逗号分隔）:
  demo            确定性合成打分器（仅用于管线自测，禁止作为实验结果，输出列会标 demo）
  openai          HF openai-community/roberta-base-openai-detector（CPU 可跑）
  hc3             HF Hello-SimpleAI/chatgpt-detector-roberta（CPU 可跑）
  radar           HF TrustSafeAI/RADAR-Vicuna-7B（CPU 推理可跑）
  mage            HF yaful/MAGE，label 0 = machine（CPU 可跑）
  ppl_baseline    GPT-2 平均负对数似然（最简统计基线）
  gltr_lite       GLTR 简化版：GPT-2 top-10/top-100 占比 + 平均对数概率 + 逻辑回归
                  （需 --calibration 提供校准集来拟合 LR，权重存入 thresholds.json）
  binoculars_lite Binoculars 简化版：双 GPT-2 族模型交叉困惑度比（gpt2 / distilgpt2）
  fast_detect_gpt Fast-DetectGPT 自实现版：条件概率曲率（GPT-2 采样/打分对，按论文解析解）
  detectgpt_lite  DetectGPT 自实现版：GPT-2 打分 + t5-small mask-filling 扰动（k=20，仅冒烟/小样本）

用法:
  python3 src/run_detector.py --detectors demo --input data/samples.jsonl --output data/demo/results_demo.csv
  python3 src/run_detector.py --detectors openai,hc3,radar,mage,ppl_baseline,gltr_lite,binoculars_lite \
      --calibration data/calibration.jsonl --input data/samples.jsonl --output data/results_basic.csv

重依赖（torch/transformers）延迟加载：环境未安装时 demo 检测器仍可运行以自测管线。
"""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS_PATH = ROOT / "data" / "thresholds.json"

# 本地模型路径（沙箱/离线环境从镜像下载权重后通过环境变量指定）
GPT2_PATH = os.environ.get("GPT2_PATH", "gpt2")
GPT2_OBSERVER_PATH = os.environ.get("GPT2_OBSERVER_PATH", GPT2_PATH)
GPT2_PERFORMER_PATH = os.environ.get("GPT2_PERFORMER_PATH", "distilgpt2")

_STATS_CACHE = {}  # (model_path, md5(text)) -> stats；同模型多检测器共享计算

# ---------------------------------------------------------------- 基础设施


def _torch():
    import torch  # 延迟加载
    return torch


def _transformers():
    import transformers  # 延迟加载
    return transformers


def label_of(row):
    """label: 1 = AI 生成，0 = 人类。由 model 字段派生（human 一律为 0）。"""
    return 0 if row.get("model", "").lower() == "human" else 1


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


class BaseDetector:
    name = "base"
    requires = []  # ["torch", "transformers"]

    def score(self, text):
        raise NotImplementedError

    def finish(self):
        """批处理收尾钩子（可选）"""
        pass


# ---------------------------------------------------------------- 合成打分器（仅管线自测）


class DemoScorer(BaseDetector):
    """确定性伪分数：按 (id) 哈希生成噪声 + 按标签加信号。

    仅用于在无 GPU/依赖的环境端到端验证评测与图表管线。
    结果文件中 detector 列恒为 demo，绝不能当作实验数据（G2-1 说明）。
    """

    name = "demo"
    requires = []

    def __init__(self, signal=0.6):
        self.signal = signal

    def score(self, text, rid=None, label=None):
        raise NotImplementedError  # 由 main 直接调用 score_row

    def score_row(self, row):
        noise = int(hashlib.md5(f"{row['id']}:{self.name}".encode()).hexdigest()[:8], 16) / 2**32
        base = noise * (1 - self.signal) + label_of(row) * self.signal
        return round(max(0.0, min(1.0, base)), 6)


# ---------------------------------------------------------------- HF 分类器族


class HFClassifier(BaseDetector):
    hf_name = ""
    ai_label_keyword = ""  # id2label 中匹配 AI 侧标签的关键词
    ai_index = None  # 显式指定 AI 侧 logit 下标（config 无字符串标签或标签为数字时使用）
    max_length = 512

    def __init__(self):
        tf = _transformers()
        torch = _torch()
        self.torch = torch
        self.tok = tf.AutoTokenizer.from_pretrained(self.hf_name)
        self.model = tf.AutoModelForSequenceClassification.from_pretrained(self.hf_name)
        self.model.eval()
        self.ai_idx = self._resolve_ai_index()

    def _resolve_ai_index(self):
        if self.ai_index is not None:
            return int(self.ai_index)
        id2label = self.model.config.id2label
        for idx, lab in id2label.items():
            if self.ai_label_keyword.lower() in str(lab).lower():
                return int(idx)
        raise RuntimeError(f"{self.hf_name} 标签 {id2label} 中找不到 AI 侧关键词 '{self.ai_label_keyword}'")

    def score(self, text):
        with self.torch.no_grad():
            inputs = self.tok(text, return_tensors="pt", truncation=True, max_length=self.max_length)
            logits = self.model(**inputs).logits
            probs = logits.softmax(-1)[0]
            return float(probs[self.ai_idx])


class OpenAIDetector(HFClassifier):
    name = "openai"
    hf_name = os.environ.get("OPENAI_DETECTOR_PATH", "openai-community/roberta-base-openai-detector")
    ai_label_keyword = "fake"  # real / fake


class HC3Detector(HFClassifier):
    name = "hc3"
    hf_name = os.environ.get("HC3_DETECTOR_PATH", "Hello-SimpleAI/chatgpt-detector-roberta")
    ai_label_keyword = "chatgpt"


class RADARDetector(HFClassifier):
    name = "radar"
    hf_name = os.environ.get("RADAR_DETECTOR_PATH", "TrustSafeAI/RADAR-Vicuna-7B")
    # config.json 无 id2label（默认 LABEL_0/LABEL_1）；官方 HF Space app.py:
    # log_softmax(logits)[:,0].exp() -> "AI-generated"，即下标 0 = AI
    ai_index = 0


class MAGEDetector(HFClassifier):
    name = "mage"
    hf_name = os.environ.get("MAGE_DETECTOR_PATH", "yaful/MAGE")
    # config.json 的 id2label 为数字 {"0":0,"1":1}；MAGE 约定 label 0 = machine, 1 = human
    ai_index = 0
    max_length = 4096  # Longformer


# ---------------------------------------------------------------- GPT-2 统计族


class CausalLM:
    """封装因果 LM 的逐 token 统计（平均对数概率 / top-k 命中率）。"""

    def __init__(self, model_name):
        tf = _transformers()
        torch = _torch()
        self.model_name = model_name
        self.torch = torch
        self.tok = tf.AutoTokenizer.from_pretrained(model_name)
        self.model = tf.AutoModelForCausalLM.from_pretrained(model_name)
        self.model.eval()

    def stats(self, text):
        """返回 (n_tokens, mean_logprob, frac_top10, frac_top100)；文本过短返回 None。"""
        key = (self.model_name, hashlib.md5(text.encode()).hexdigest())
        if key in _STATS_CACHE:
            return _STATS_CACHE[key]
        torch = self.torch
        ids = self.tok.encode(text)
        if len(ids) < 8:
            _STATS_CACHE[key] = None
            return None
        x = torch.tensor([ids])
        with torch.no_grad():
            logits = self.model(x).logits  # (1, T, V)
        logprobs = torch.log_softmax(logits[0, :-1], dim=-1)  # 预测下一个 token
        targets = x[0, 1:]
        n = targets.shape[0]
        tok_lp = logprobs.gather(1, targets.view(-1, 1)).squeeze(1)
        mean_lp = float(tok_lp.mean())
        top100 = logprobs.topk(100, dim=-1).indices  # (n, 100)
        hit = (top100 == targets.view(-1, 1))
        frac_top10 = float(hit[:, :10].float().mean())
        frac_top100 = float(hit.float().mean())
        result = (n, mean_lp, frac_top10, frac_top100)
        _STATS_CACHE[key] = result
        return result


class PPLBaseline(BaseDetector):
    """GPT-2 平均对数概率基线。分数越高 → 困惑度越低 → 越像机器文本。

    说明: 同族模型下 AI 文本的困惑度更低，即平均对数概率更接近 0，
    因此直接以 mean logprob 作为「越高越像 AI」的分数（勿取负号）。
    """

    name = "ppl_baseline"

    def __init__(self):
        self.lm = CausalLM(GPT2_PATH)

    def score(self, text):
        s = self.lm.stats(text)
        if s is None:
            return float("nan")
        return s[1]


class BinocularsLite(BaseDetector):
    """Binoculars 简化版：交叉困惑度比 ppl(observer)/ppl(performer)。

    论文用 Falcon-7B 对；本实现换 gpt2/distilgpt2 供 CPU 冒烟与量级预研，
    精度不可直接对标论文数值。

    分数方向：论文中 Binoculars 分数越低越像机器（判据 score < threshold → machine）。
    本管线约定「分数越高越像 AI」，故返回负的比值（-ppl_observer/ppl_performer），
    排序与论文完全一致。实测本 lite 代用模型对在 HC3 上方向弱且分文体不一致
    （AUROC 约 0.62，wiki/finance/medicine 上 AI 低于人类、eli5/open_qa 上相反），
    仅作管线演示，不能代表官方 Binoculars 性能。
    """

    name = "binoculars_lite"

    def __init__(self):
        self.observer = CausalLM(GPT2_OBSERVER_PATH)
        self.performer = CausalLM(GPT2_PERFORMER_PATH)

    def score(self, text):
        so, sp = self.observer.stats(text), self.performer.stats(text)
        if so is None or sp is None:
            return float("nan")
        ppl_o, ppl_p = math.exp(-so[1]), math.exp(-sp[1])
        return -(ppl_o / ppl_p)


class FastDetectGPT(BaseDetector):
    """Fast-DetectGPT：条件概率曲率（Bao et al., ICLR 2024, arXiv:2310.05130）。

    按论文 Algorithm 1 + Appendix B 解析解自实现（官方仓库 GitHub 当前不可达，非官方代码）：
        d(x) = (log p(x) - mu_tilde) / sqrt(var_tilde)
        mu_tilde  = sum_j sum_v q_j(v) * log p_j(v)
        var_tilde = sum_j ( sum_v q_j(v) * log2 p_j(v) - mu_tilde_j^2 )
    q 为采样模型、p 为打分模型（默认均为本地 GPT-2；同模型时退化为单次前向）。
    d 越高越像机器生成。论文级数值使用 gpt-neo-2.7B / llama3-8b 等更大模型对，
    GPT-2 对仅作冒烟与对照，精度不可直接对标论文结果。
    """

    name = "fast_detect_gpt"

    def __init__(self):
        tf = _transformers()
        torch = _torch()
        self.torch = torch
        self.tok = tf.AutoTokenizer.from_pretrained(GPT2_PATH)
        self.q = tf.AutoModelForCausalLM.from_pretrained(GPT2_PATH)
        self.q.eval()
        score_path = os.environ.get("FASTDETECTGPT_SCORING_PATH", GPT2_PATH)
        self.same = (score_path == GPT2_PATH)
        if self.same:
            self.p = self.q
        else:
            self.p = tf.AutoModelForCausalLM.from_pretrained(score_path)
            self.p.eval()

    def score(self, text):
        ids = self.tok.encode(text)
        if len(ids) < 8:
            return float("nan")
        torch = self.torch
        x = torch.tensor([ids])
        with torch.no_grad():
            logits_q = self.q(x).logits[0, :-1]  # (T-1, V) 预测下一 token
            logits_p = logits_q if self.same else self.p(x).logits[0, :-1]
            logq = torch.log_softmax(logits_q, dim=-1)
            logp = torch.log_softmax(logits_p, dim=-1)
            targets = x[0, 1:]
            logp_x = logp.gather(1, targets.view(-1, 1)).squeeze(1).sum()
            q = logq.exp()
            mu_j = (q * logp).sum(-1)                 # (T-1,)
            second_j = (q * logp * logp).sum(-1)      # (T-1,)
            mu = mu_j.sum()
            var = (second_j - mu_j ** 2).sum().clamp_min(1e-12)
            return float((logp_x - mu) / torch.sqrt(var))


class DetectGPTLite(BaseDetector):
    """DetectGPT：概率曲率（Mitchell et al., ICML 2023, arXiv:2301.11305）。

    按论文 Algorithm 1 自实现（官方仓库 GitHub 当前不可达，非官方代码）：
        d(x) = (log p(x) - mean_i log p(x~_i)) / std_i log p(x~_i)
    扰动函数 q：用 T5 mask-filling 模型把原文随机连续 span（2 词）替换为
    <extra_id_0> 并采样生成填充文本。d 越高越像机器生成。
    官方默认 k=100 次扰动 + T5-large 填充；本 CPU 实现默认 k=20 + t5-small
    （环境变量 DETECTGPT_K / DETECTGPT_PERTURB_MODEL / GPT2_PATH 可改），
    仅用于冒烟与小样本对照，全量 666 条在 CPU 上不可行。
    """

    name = "detectgpt_lite"
    SPAN_WORDS = 2

    def __init__(self):
        tf = _transformers()
        torch = _torch()
        self.torch = torch
        self.gpt_tok = tf.AutoTokenizer.from_pretrained(GPT2_PATH)
        self.gpt = tf.AutoModelForCausalLM.from_pretrained(GPT2_PATH)
        self.gpt.eval()
        self.t5_name = os.environ.get("DETECTGPT_PERTURB_MODEL", "models/t5-small")
        self.t5_tok = tf.AutoTokenizer.from_pretrained(self.t5_name)
        self.t5 = tf.T5ForConditionalGeneration.from_pretrained(self.t5_name)
        self.t5.eval()
        self.k = int(os.environ.get("DETECTGPT_K", "20"))

    def _logp(self, text):
        ids = self.gpt_tok.encode(text)
        if len(ids) < 8:
            return None
        torch = self.torch
        x = torch.tensor([ids])
        with torch.no_grad():
            logits = self.gpt(x).logits[0, :-1]
            lp = torch.log_softmax(logits, dim=-1)
            targets = x[0, 1:]
            return float(lp.gather(1, targets.view(-1, 1)).squeeze(1).sum())

    def _perturb(self, words, rng):
        if len(words) < self.SPAN_WORDS + 2:
            return None
        start = rng.randrange(0, len(words) - self.SPAN_WORDS + 1)
        masked = " ".join(words[:start] + ["<extra_id_0>"] + words[start + self.SPAN_WORDS:])
        enc = self.t5_tok(masked, return_tensors="pt", truncation=True, max_length=512)
        with self.torch.no_grad():
            out = self.t5.generate(**enc, max_new_tokens=8, do_sample=True, top_p=0.96)
        fill = self.t5_tok.decode(out[0], skip_special_tokens=True).strip()
        if not fill:
            return None
        return " ".join(words[:start] + fill.split() + words[start + self.SPAN_WORDS:])

    def score(self, text):
        words = text.split()
        logp_x = self._logp(text)
        if logp_x is None:
            return float("nan")
        rng = random.Random(int(hashlib.md5(text.encode()).hexdigest()[:8], 16))
        vals = []
        for _ in range(self.k):
            for _attempt in range(3):
                pt = self._perturb(words, rng)
                if pt is None:
                    continue
                lp = self._logp(pt)
                if lp is not None and math.isfinite(lp):
                    vals.append(lp)
                    break
        if len(vals) < 2:
            return float("nan")
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
        std = math.sqrt(var) if var > 0 else 1e-12
        return float((logp_x - mean) / std)


class GLTRLite(BaseDetector):
    """GLTR 简化版：[top10 占比, top100 占比, 平均对数概率] + 逻辑回归。

    需在校准集上拟合（--calibration），权重存 thresholds.json['gltr_lite']。
    原理与论文一致（top-k 排名偏移 + 单一统计量），非官方实现。
    """

    name = "gltr_lite"

    def __init__(self, calibration_rows=None):
        self.lm = CausalLM(GPT2_PATH)
        self.w = self.b = None
        if calibration_rows:
            self.fit(calibration_rows)

    def feats(self, text):
        s = self.lm.stats(text)
        if s is None:
            return None
        return [s[2], s[3], s[1]]

    def fit(self, rows, epochs=200, lr=0.5):
        import numpy as np  # 仅拟合时需要 numpy
        X, y = [], []
        for r in rows:
            f = self.feats(r.get("text", ""))
            if f:
                X.append(f)
                y.append(label_of(r))
        X = np.array(X)
        y = np.array(y)
        # 记录标准化参数（原始空间的均值/方差），保证 score() 与 fit() 使用同一变换
        self.mu, self.sd = X.mean(0), X.std(0)
        X = (X - self.mu) / (self.sd + 1e-9)
        w = np.zeros(X.shape[1])
        b = 0.0
        for _ in range(epochs):
            p = 1 / (1 + np.exp(-(X @ w + b)))
            grad_w = X.T @ (p - y) / len(y)
            grad_b = (p - y).mean()
            w -= lr * grad_w
            b -= lr * grad_b
        self.w, self.b = w.tolist(), float(b)
        self._save_weights()

    def _save_weights(self):
        data = {}
        if THRESHOLDS_PATH.exists():
            data = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
        entry = data.get(self.name, {}) if isinstance(data.get(self.name), dict) else {}
        entry.update({"w": self.w, "b": self.b, "mu": list(self.mu), "sd": list(self.sd)})
        data[self.name] = entry  # 增量合并，保留 calibrate 写入的 threshold 等字段
        THRESHOLDS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def score(self, text):
        if self.w is None:
            raise RuntimeError("gltr_lite 需要先在校准集上拟合（传 --calibration）")
        f = self.feats(text)
        if f is None:
            return float("nan")
        import numpy as np
        x = (np.array(f) - np.array(self.mu)) / (np.array(self.sd) + 1e-9)
        return float(1 / (1 + math.exp(-(float(x @ np.array(self.w)) + self.b))))


DETECTORS = {
    "demo": DemoScorer,
    "openai": OpenAIDetector,
    "hc3": HC3Detector,
    "radar": RADARDetector,
    "mage": MAGEDetector,
    "ppl_baseline": PPLBaseline,
    "binoculars_lite": BinocularsLite,
    "fast_detect_gpt": FastDetectGPT,
    "detectgpt_lite": DetectGPTLite,
    "gltr_lite": GLTRLite,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(ROOT / "data" / "samples.jsonl"))
    ap.add_argument("--output", default=str(ROOT / "data" / "results_basic.csv"))
    ap.add_argument("--detectors", default="demo")
    ap.add_argument("--calibration", default=None, help="校准集 JSONL（gltr_lite 拟合用）")
    ap.add_argument("--text-field", default="text", help="读取文本的行字段（S3 规避样本用 new_text）")
    ap.add_argument("--carry", default="", help="透传到输出 CSV 的输入字段，逗号分隔（如 evader,strength）")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--start", type=int, default=0, help="起始行（分段执行用）")
    ap.add_argument("--end", type=int, default=0, help="结束行（不含）；0 表示到末尾")
    ap.add_argument("--demo-signal", type=float, default=0.25,
                    help="demo 打分器的标签信号强度，0.25 时 AUROC 约 0.78（有重叠，适合测图表）")
    args = ap.parse_args()

    rows = load_jsonl(args.input)
    if args.limit:
        rows = rows[: args.limit]
    if args.end:
        rows = rows[args.start: args.end]
    elif args.start:
        rows = rows[args.start:]
    cal_rows = load_jsonl(args.calibration) if args.calibration else []

    carry = [c for c in args.carry.split(",") if c]
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    n_fail = 0
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        header = ["id", "detector", "score", "label", "genre", "model", "length"] + carry
        writer.writerow(header)
        for det_name in [d.strip() for d in args.detectors.split(",") if d.strip()]:
            if det_name not in DETECTORS:
                print(f"[跳过] 未知检测器: {det_name}（可用: {', '.join(DETECTORS)}）")
                continue
            cls = DETECTORS[det_name]
            if det_name == "demo":
                det = cls(signal=args.demo_signal)
            elif det_name == "gltr_lite":
                if not cal_rows:
                    print("[跳过] gltr_lite 需要 --calibration 校准集")
                    continue
                det = cls(calibration_rows=cal_rows)
            else:
                det = cls()
            print(f"[{det_name}] 开始评分 {len(rows)} 条...")
            t0 = time.time()
            for r in rows:
                score, err = "", ""
                try:
                    if det_name == "demo":
                        score = det.score_row(r)  # demo 用行级确定性打分
                    else:
                        score = det.score(r.get(args.text_field, ""))
                        if isinstance(score, float) and math.isnan(score):
                            err = "too_short"
                except Exception as e:  # noqa: BLE001 - 显式记录失败，禁止静默（G2-1）
                    err = f"{type(e).__name__}: {e}"
                    n_fail += 1
                writer.writerow(
                    [r["id"], det_name, score, label_of(r), r.get("genre", ""), r.get("model", ""),
                     r.get("length", len(r.get(args.text_field, "")))]
                    + [r.get(c, "") for c in carry]
                )
                if err:
                    print(f"  [失败] {r['id']}: {err}")
            det.finish()
            print(f"[{det_name}] 完成，耗时 {time.time()-t0:.1f}s")
    print(f"\n输出: {out_path}；失败 {n_fail} 条（已显式记录，无静默失败）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
