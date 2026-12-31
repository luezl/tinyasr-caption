"""把 HuggingFace 上的 shun89/opus-mt-ja-zh 转换成 CTranslate2 int8 模型，输出到 models/mt-ja-zh。

用法（需要一个装了 torch / transformers / ctranslate2 / sentencepiece 的 Python 环境，
例如用 uv 建一个临时虚拟环境，不要装进 runtime/venv）：

    uv venv .convert --python 3.12
    uv pip install --python .convert\\Scripts\\python.exe torch transformers ctranslate2 sentencepiece
    .convert\\Scripts\\python.exe tools\\convert_mt.py
"""

import json
import os
import pathlib
import shutil
import subprocess
import time
import urllib.request

import ctranslate2
from ctranslate2.converters import transformers as ctt

REPO = "shun89/opus-mt-ja-zh"
FILES = [
    "config.json",
    "generation_config.json",
    "pytorch_model.bin",
    "source.spm",
    "target.spm",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.json",
]
HOSTS = ["https://huggingface.co", "https://hf-mirror.com"]


class KeepPadMarian(ctt.MarianMTLoader):
    """保留 Marian 的 <pad> 词表行（该模型微调时用到了 pad 行的 embedding，
    官方转换器会丢弃它导致输出乱码），并让解码从 <pad> 开始。"""

    def get_model_spec(self, model):
        model.config.normalize_before = False
        model.config.normalize_embedding = False
        return ctt.BartLoader.get_model_spec(self, model)

    def set_config(self, config, model, tokenizer):
        ctt.BartLoader.set_config(self, config, model, tokenizer)

    def set_decoder(self, spec, decoder):
        ctt.BartLoader.set_decoder(self, spec, decoder)

    def get_vocabulary(self, model, tokenizer):
        return ctt.BartLoader.get_vocabulary(self, model, tokenizer)


def _remote_size(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "tinyasr-caption-deploy"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return int(resp.headers.get("Content-Length") or 0)


def _curl_download(url, dest):
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        return False
    cmd = [
        curl, "-fL", "-C", "-", "--retry", "3", "--retry-delay", "2",
        "--connect-timeout", "20", "--max-time", "600", "-o", str(dest), url,
    ]
    ret = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ret.returncode == 0 and dest.exists() and dest.stat().st_size > 0


def _urllib_download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "tinyasr-caption-deploy"})
    with urllib.request.urlopen(req, timeout=90) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    return dest.exists() and dest.stat().st_size > 0


def download_one(name, dest):
    if dest.exists() and dest.stat().st_size > 0:
        for host in HOSTS:
            try:
                size = _remote_size(f"{host}/{REPO}/resolve/main/{name}")
            except Exception:
                continue
            if size == 0 or size == dest.stat().st_size:
                return
            print("incomplete", name, "(will re-download)", flush=True)
            break
        else:
            return
        dest.unlink()
    last = None
    for attempt in range(8):
        host = HOSTS[attempt % len(HOSTS)]
        url = f"{host}/{REPO}/resolve/main/{name}"
        try:
            ok = _curl_download(url, dest) or _urllib_download(url, dest)
            if ok:
                print("downloaded", name, flush=True)
                return
        except Exception as exc:
            last = exc
            print("retry", name, "from", host, ":", exc, flush=True)
        time.sleep(2)
    raise RuntimeError(f"failed to download {name}: {last}")


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    src = root / ".convert" / "opus_ja_zh_src"
    out = root / "models" / "mt-ja-zh"
    src.mkdir(parents=True, exist_ok=True)

    for name in FILES:
        download_one(name, src / name)

    ctt._MODEL_LOADERS["MarianConfig"] = KeepPadMarian()
    out.mkdir(parents=True, exist_ok=True)
    ctt.TransformersConverter(str(src)).convert(str(out), quantization="int8", force=True)

    cfg_path = out / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not cfg.get("bos_token"):
        cfg["bos_token"] = "</s>"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    for name in ("source.spm", "target.spm"):
        shutil.copy(src / name, out / name)

    print("converted ->", out)


if __name__ == "__main__":
    main()
