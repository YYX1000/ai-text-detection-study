"""S3 · Kirchenbauer 词表水印：生成端嵌入 + 检测端 z 分数（门禁 G3-5）

实现说明（诚实性声明）:
  - 官方实现（jwkirchenbauer/LM-watermarking）用 hash 种子对词表做随机划分；
    本实现用等价的「按 hash(salt, prev_token, token) < gamma 均匀判定」的哈希切分，
    统计性质与原文一致（绿表命中 ~ Bernoulli(gamma)），但不与官方代码逐位兼容。
  - 原论文推荐参数 gamma=0.25, delta=2.0；检测统计 z=(|s|-gamma*T)/sqrt(gamma(1-gamma)T)。

模块:
  green(token_id, prev_id)     判断 token 是否落绿表（双方共用同一密钥与规则）
  detect(token_ids)            检测：返回 (绿词数, T, z)
  WatermarkLogitsProcessor     HF transformers 的 generate() logits 处理器（生成端，延迟加载）
  --self-test                  无依赖的统计正确性自测

用法:
  python3 src/watermark/kirchenbauer.py --self-test
  # 真实生成（需 transformers + 任意 HF 因果 LM）:
  #   见 run_watermark_experiment.py
"""
import argparse
import hashlib
import math
import random
import sys


class WatermarkKey:
    def __init__(self, salt="hc3-study", gamma=0.25, delta=2.0):
        self.salt = salt
        self.gamma = gamma
        self.delta = delta

    def green(self, token_id, prev_id):
        """确定性绿表判定：hash(salt, prev, token) 归一化后 < gamma。"""
        h = hashlib.sha256(f"{self.salt}|{prev_id}|{token_id}".encode()).digest()
        return int.from_bytes(h[:8], "big") / 2**64 < self.gamma

    def detect(self, token_ids, threshold_z=4.0):
        """对 token 序列检测水印（每个 token 以其前一个 token 为条件）。"""
        if len(token_ids) < 2:
            return 0, 0, 0.0, False
        T = len(token_ids) - 1
        n_green = sum(1 for i in range(1, len(token_ids)) if self.green(token_ids[i], token_ids[i - 1]))
        z = (n_green - self.gamma * T) / math.sqrt(self.gamma * (1 - self.gamma) * T)
        return n_green, T, z, z > threshold_z


def make_processor(key, vocab_size):
    """构造 HF generate() 的 LogitsProcessor（延迟加载 transformers）。"""
    from transformers import LogitsProcessor

    class _Proc(LogitsProcessor):
        def __call__(self, input_ids, scores):
            prev = int(input_ids[0, -1])
            for tok in range(scores.shape[-1]):
                if key.green(tok, prev):
                    scores[0, tok] += key.delta
            return scores

    return _Proc()


def generate(prompt, model_name="gpt2", max_new_tokens=200, key=None):
    """带水印生成（需 transformers；检测端只需 token id 与密钥）。"""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    key = key or WatermarkKey()
    tok = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name)
    model.eval()
    inputs = tok(prompt, return_tensors="pt")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens,
                             do_sample=True, top_k=0, temperature=0.7,
                             logits_processor=[make_processor(key, model.config.vocab_size)])
    text = tok.decode(out[0], skip_special_tokens=True)
    n_green, T, z, detected = key.detect(out[0].tolist())
    return {"text": text, "token_ids": out[0].tolist(), "n_green": n_green,
            "T": T, "z": round(z, 3), "detected": detected}


def self_test():
    key = WatermarkKey()
    rng = random.Random(7)
    T = 300
    # 模拟水印文本: 每步以「当前前一个 token」为条件，90% 概率选出落绿表的 token
    # （模拟生成端 delta 偏置后的命中率），10% 为普通采样
    seq = [rng.randrange(100000)]
    for _ in range(T):
        prev = seq[-1]
        if rng.random() < 0.9:
            tok = rng.randrange(100000)
            for _ in range(200):  # 平均 ~1/gamma=4 次即可命中
                if key.green(tok, prev):
                    break
                tok = rng.randrange(100000)
            seq.append(tok)
        else:
            seq.append(rng.randrange(100000))
    # 普通文本: 无偏随机
    plain = [rng.randrange(100000) for _ in range(T + 1)]
    n_w, Tw, z_w, d_w = key.detect(seq)
    n_p, Tp, z_p, d_p = key.detect(plain)
    # 无偏随机文本绿表命中应接近 gamma*T，z ~ N(0,1)
    assert z_w > 4 and d_w, f"水印文本未被检出 z={z_w}"
    assert abs(z_p) < 3 and not d_p, f"普通文本被误判 z={z_p}"
    print(f"水印文本: 绿词 {n_w}/{Tw}（模拟命中率 90%），z={z_w:.2f} -> 检出={d_w}")
    print(f"普通文本: 绿词 {n_p}/{Tp}（期望约 {key.gamma*Tp:.0f}），z={z_p:.2f} -> 检出={d_p}")
    print("[PASS] Kirchenbauer 水印检测统计自测通过")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--gamma", type=float, default=0.25)
    ap.add_argument("--delta", type=float, default=2.0)
    ap.add_argument("--salt", default="hc3-study")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        sys.exit(0)
    print("生成端用法见 run_watermark_experiment.py；或作为库调用 generate(prompt)")
