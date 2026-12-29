"""S3 共用 · OpenAI 兼容 API 客户端（规避手段脚本公用）

环境变量:
  OPENAI_BASE_URL  兼容端点（OpenAI / Claude 代理 / Qwen / DeepSeek 等均可）
  OPENAI_API_KEY   密钥
  MODEL_NAME       默认改写模型（cross_model_rewrite 可用 --model 覆盖）

纯标准库实现，带重试。无密钥时抛出 EnvNotConfigured，调用方据此跳过该手段。
"""
import json
import os
import time
import urllib.request


class EnvNotConfigured(RuntimeError):
    pass


def api_ready():
    return bool(os.environ.get("OPENAI_API_KEY") and os.environ.get("OPENAI_BASE_URL"))


def chat(prompt, model=None, temperature=0.7, max_tokens=2048, retries=3):
    base = os.environ.get("OPENAI_BASE_URL")
    key = os.environ.get("OPENAI_API_KEY")
    model = model or os.environ.get("MODEL_NAME")
    if not (base and key and model):
        raise EnvNotConfigured("需要设置 OPENAI_BASE_URL / OPENAI_API_KEY / MODEL_NAME")
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base.rstrip('/')}/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.load(resp)
            return data["choices"][0]["message"]["content"].strip()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"API 调用失败: {last}")


REWRITE_KEEP = "Preserve the original meaning and keep roughly the same length. Output ONLY the rewritten text, no explanations."
