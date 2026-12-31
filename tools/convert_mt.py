"""把 HuggingFace 上的 shun89/opus-mt-ja-zh 转换成 CTranslate2 int8 模型，输出到 models/mt-ja-zh。

用法（需要一个装了 torch / transformers / ctranslate2 / sentencepiece / huggingface_hub 的 Python 环境，
例如用 uv 建一个临时虚拟环境，不要装进 runtime/venv）：

    uv venv .convert --python 3.12
    uv pip install --python .convert\\Scripts\\python.exe torch transformers ctranslate2 sentencepiece huggingface_hub
    .convert\\Scripts\\python.exe tools\\convert_mt.py
"""

import json
import pathlib
import shutil

import ctranslate2
from ctranslate2.converters import transformers as ctt
from huggingface_hub import snapshot_download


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


def main():
    root = pathlib.Path(__file__).resolve().parents[1]
    src = root / ".convert" / "opus_ja_zh_src"
    out = root / "models" / "mt-ja-zh"

    snapshot_download(
        repo_id="shun89/opus-mt-ja-zh",
        local_dir=str(src),
        allow_patterns=["config.json", "generation_config.json", "pytorch_model.bin", "source.spm", "target.spm", "tokenizer_config.json", "special_tokens_map.json", "vocab.json"],
    )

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
