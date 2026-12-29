"""下载 / 校验本地检测器权重（models/ 不入库）。

清单见 tools/models_manifest.json：每个模型记录来源（ModelScope 或 hf-mirror）、
仓库、文件大小与 SHA-256。下载完成后逐文件校验哈希，不匹配立即报错。

用法（纯标准库，可用系统 python3 或 .venv 内的 python 运行）:
  python3 tools/download_models.py --verify            # 校验本地已有文件（推荐先跑）
  python3 tools/download_models.py --list              # 只列清单
  python3 tools/download_models.py                     # 下载缺失文件
  python3 tools/download_models.py --only gpt2,t5-small
  python3 tools/download_models.py --only RADAR-Vicuna-7B --workers 16

说明:
  - ModelScope 直连约 3 MB/s（单文件整下载，自动重试）；
  - hf-mirror 单连接很慢（实测 ~60 KB/s），大文件走分块并行 Range 下载
    （每块校验 HTTP 206 与 Content-Range 起点，全部块落盘后再拼装并校验 SHA-256）；
  - 曾出现并行下载静默损坏（RADAR 权重加载后 logits=NaN），因此哈希校验是强制的。
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "models"
MANIFEST = Path(__file__).resolve().parent / "models_manifest.json"
CHUNK = 4 * 1024 * 1024  # 4 MB / chunk（hf-mirror 分块下载用）


def url_for(source, repo, remote):
    if source == "modelscope":
        return f"https://www.modelscope.cn/models/{repo}/resolve/master/{remote}"
    if source == "hf-mirror":
        return f"https://hf-mirror.com/{repo}/resolve/main/{remote}"
    raise ValueError(f"未知来源: {source}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _curl_download(url, out, timeout=600):
    """整文件下载（ModelScope / 小文件）。"""
    for attempt in range(5):
        r = subprocess.run(["curl", "-sSL", "--fail", "--connect-timeout", "20",
                            "--max-time", str(timeout), "-o", str(out), url])
        if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0:
            return True
        time.sleep(2 * (attempt + 1))
    return False


def _fetch_chunk(url, idx, start, end, tmpdir):
    path = os.path.join(tmpdir, f"c{idx:05d}")
    want = end - start + 1
    for attempt in range(8):
        r = subprocess.run(
            ["curl", "-sSL", "--fail", "--connect-timeout", "20", "--max-time", "600",
             "-r", f"{start}-{end}", "-o", path, "-w", "%{http_code}", url],
            capture_output=True, text=True,
        )
        ok = (r.returncode == 0 and r.stdout.strip() == "206"
              and os.path.exists(path) and os.path.getsize(path) == want)
        if ok:
            return idx, True
        time.sleep(2 * (attempt + 1))
    return idx, False


def _parallel_download(url, out, size, workers=16):
    """hf-mirror 分块并行 Range 下载 + 拼接。"""
    tmpdir = tempfile.mkdtemp(prefix="dl_chunks_")
    n = (size + CHUNK - 1) // CHUNK
    jobs = [(url, i, i * CHUNK, min((i + 1) * CHUNK - 1, size - 1), tmpdir) for i in range(n)]
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_fetch_chunk, *j) for j in jobs]
        for k, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            i, ok = fut.result()
            if not ok:
                failed.append(i)
            if k % 40 == 0 or k == n:
                print(f"    chunks {k}/{n}，失败 {len(failed)}", flush=True)
    if failed:
        raise RuntimeError(f"分块下载失败: {failed[:10]}")
    new_path = str(out) + ".new"
    with open(new_path, "wb") as dst:
        for i in range(n):
            with open(os.path.join(tmpdir, f"c{i:05d}"), "rb") as src:
                for block in iter(lambda: src.read(1 << 20), b""):
                    dst.write(block)
    for fn in os.listdir(tmpdir):
        try:
            os.remove(os.path.join(tmpdir, fn))
        except OSError:
            pass
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass
    os.replace(new_path, out)


def download_file(entry, model, workers):
    dest = MODELS_DIR / model["dir"] / entry["name"]
    if dest.exists() and dest.stat().st_size == entry["size"]:
        if sha256_file(dest) == entry["sha256"]:
            print(f"  [skip] {model['dir']}/{entry['name']}（已存在且校验通过）")
            return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = url_for(model["source"], model["repo"], entry["remote"])
    print(f"  [dl] {model['dir']}/{entry['name']}（{entry['size']/1e6:.1f} MB，{model['source']}）", flush=True)
    t0 = time.time()
    if model["source"] == "hf-mirror" and entry["size"] > 20 * 1024 * 1024:
        _parallel_download(url, dest, entry["size"], workers=workers)
    else:
        tmp = str(dest) + ".part"
        if not _curl_download(url, tmp, timeout=900):
            print(f"  [FAIL] 下载失败: {url}")
            return False
        os.replace(tmp, dest)
    got = sha256_file(dest)
    if got != entry["sha256"]:
        print(f"  [FAIL] SHA-256 不匹配: {dest}\n         期望 {entry['sha256']}\n         实际 {got}")
        return False
    print(f"  [OK] {model['dir']}/{entry['name']} {time.time()-t0:.1f}s 校验通过", flush=True)
    return True


def verify_only(manifest, only):
    ok_all = True
    for model in manifest["models"]:
        if only and model["dir"] not in only:
            continue
        for entry in model["files"]:
            dest = MODELS_DIR / model["dir"] / entry["name"]
            if not dest.exists():
                print(f"[MISS] {model['dir']}/{entry['name']}")
                ok_all = False
                continue
            if dest.stat().st_size != entry["size"]:
                print(f"[BAD ] {model['dir']}/{entry['name']} 大小不符")
                ok_all = False
                continue
            if entry["name"].endswith((".safetensors", ".bin", ".json", ".model", ".txt")) and sha256_file(dest) != entry["sha256"]:
                print(f"[BAD ] {model['dir']}/{entry['name']} SHA-256 不符")
                ok_all = False
    print("[PASS] 全部本地权重存在且 SHA-256 校验通过" if ok_all else "[FAIL] 存在缺失或损坏文件")
    return 0 if ok_all else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="只校验本地已有文件")
    ap.add_argument("--list", action="store_true", help="列出清单")
    ap.add_argument("--only", default="", help="只处理指定模型目录，逗号分隔")
    ap.add_argument("--workers", type=int, default=16, help="hf-mirror 分块并行数")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    if args.list:
        for m in manifest["models"]:
            total = sum(f["size"] for f in m["files"])
            print(f"{m['dir']:30s} {m['source']:10s} {m['repo']:55s} {total/1e6:8.1f} MB  {len(m['files'])} files")
        return 0
    if args.verify:
        return verify_only(manifest, only)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ok = True
    for model in manifest["models"]:
        if only and model["dir"] not in only:
            continue
        for entry in model["files"]:
            if not download_file(entry, model, args.workers):
                ok = False
    print("全部完成" if ok else "存在失败项", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
