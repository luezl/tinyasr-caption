import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
import urllib.request

CJK = r"\u4e00-\u9fff\u3000-\u303f\uff00-\uffef"
_CJK_SPACE = re.compile(rf"(?<=[{CJK}])\s+(?=[{CJK}])")
_SPACE_PUNCT = re.compile(rf"\s+(?=[，。！？：；、）」』】])")
_LEAD_SPACE = re.compile(r"^\s+|\s+$")


def polish(text):
    text = text.replace("▁", " ").strip()
    text = _CJK_SPACE.sub("", text)
    text = _SPACE_PUNCT.sub("", text)
    text = _LEAD_SPACE.sub("", text)
    return text


class MtTranslator:
    def __init__(self, model_dir, threads=4):
        import ctranslate2
        import sentencepiece as spm

        self.sp_src = spm.SentencePieceProcessor(model_file=str(model_dir / "source.spm"))
        self.sp_tgt = spm.SentencePieceProcessor(model_file=str(model_dir / "target.spm"))
        self.engine = ctranslate2.Translator(
            str(model_dir),
            device="cpu",
            intra_threads=threads,
            inter_threads=1,
            compute_type="int8",
        )

    def translate(self, text, beam=1):
        text = text.strip()
        if not text:
            return ""
        tokens = self.sp_src.encode(text, out_type=str) + ["</s>"]
        result = self.engine.translate_batch(
            [tokens],
            beam_size=beam,
            num_hypotheses=1,
            max_decoding_length=200,
        )
        return polish(self.sp_tgt.decode(result[0].hypotheses[0]))

    def close(self):
        pass


def _log(msg):
    try:
        from pathlib import Path
        p = Path(__file__).resolve().parent.parent / "app.log"
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def load_glossary(path):
    terms = []
    p = pathlib.Path(path)
    if not p.exists():
        return terms
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        src, tgt = line.split("=>", 1)
        src, tgt = src.strip(), tgt.strip()
        if src and tgt:
            terms.append((src, tgt))
    return terms


class PlamoTranslator:
    """PLaMo 3 Translate 0.8B served by a local llama-server process."""

    def __init__(self, gguf_path, server_exe, threads=4, glossary=(), ctx=4096):
        self.gguf_path = str(gguf_path)
        self.server_exe = str(server_exe)
        self.threads = max(1, int(threads))
        self.ctx = ctx
        self.glossary = list(glossary)
        self.port = _free_port()
        self.proc = None
        self._start()

    def _start(self):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        cmd = [
            self.server_exe,
            "-m", self.gguf_path,
            "-c", str(self.ctx),
            "--host", "127.0.0.1",
            "--port", str(self.port),
            "--alias", "plamo",
            "-t", str(self.threads),
        ]
        _log("starting llama-server: threads=%d ctx=%d port=%d" % (self.threads, self.ctx, self.port))
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
        deadline = time.time() + 60
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("llama-server exited with code %s" % self.proc.returncode)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2) as resp:
                    if resp.status == 200:
                        _log("llama-server ready after %.1fs" % (time.time() - (deadline - 60)))
                        return
            except Exception:
                time.sleep(0.3)
        self.close()
        raise RuntimeError("llama-server did not become ready in time")

    def _prompt(self, text):
        parts = ["<|plamo:tag|>dataset<|plamo:msg|>translation"]
        if self.glossary:
            parts.append("<|plamo:tag|>glossary")
            for src, tgt in self.glossary:
                parts.append(f"<|plamo:index|>{src}<|plamo:item|>{tgt}")
        parts.append("<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>" + text)
        parts.append("<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>zh-hans<|plamo:msg|>")
        return "".join(parts)

    def translate(self, text, beam=1):
        text = text.strip()
        if not text:
            return ""
        body = json.dumps(
            {
                "prompt": self._prompt(text),
                "temperature": 0,
                "n_predict": 512,
                "stop": ["<|plamo:tag|>", "<|plamo:bos|>"],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/completion",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        out = polish(data.get("content", ""))
        _log(f"plamo {data.get('timings', {}).get('predicted_per_second', 0):.1f} tok/s | {text[:24]} -> {out[:24]}")
        return out

    def close(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


def create_translator(threads=None):
    from . import config

    threads = threads or config.cpu_threads()
    if config.PLAMO_GGUF.exists() and config.LLAMA_SERVER.exists():
        try:
            return PlamoTranslator(
                config.PLAMO_GGUF,
                config.LLAMA_SERVER,
                threads=threads,
                glossary=load_glossary(config.GLOSSARY),
            )
        except Exception as exc:
            _log("PLaMo translator failed to start, falling back to opus-mt: %s" % exc)
            print("PLaMo translator failed to start, falling back to opus-mt:", exc, file=sys.stderr)
    else:
        _log("PLaMo model missing: %s / %s" % (config.PLAMO_GGUF, config.LLAMA_SERVER))
    return MtTranslator(config.MT_JA_ZH, threads=threads)
