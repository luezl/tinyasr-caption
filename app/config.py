import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
DLL_PATH = MODELS / "tinyasr.dll"
VAD_PATH = MODELS / "silero_vad.onnx"

ASR_MODELS = {
    "ja": MODELS / "ja.tzf",
    "zh": MODELS / "zh.tzf",
    "en": MODELS / "en-ru-uk.tzf",
}

MT_JA_ZH = MODELS / "mt-ja-zh"

# 本地 LLM 翻译（PLaMo 3 Translate 0.8B，经 llama-server 提供服务）
PLAMO_GGUF = MODELS / "plamo-0.8b" / "plamo-3-translate-0.8b-Q4_K_M.gguf"
LLAMA_SERVER = ROOT / "runtime" / "llama" / "llama-server.exe"
GLOSSARY = ROOT / "glossary.txt"

SR = 16000

LANG_LABEL = {"zh": "中文", "ja": "日本語", "en": "English"}
LANG_SHORT = {"zh": "中文", "ja": "日语", "en": "英语"}

# 字幕排版
MAX_SEGMENT_CHARS = 44
SENTENCE_END_RE = re.compile(r"[。！？!?]|[.](?=\s|$)")
COMMA_RE = re.compile(r"[、，,;；]")

# 翻译节流（秒）：实时字幕的续译请求间隔
LIVE_TRANSLATE_INTERVAL = 0.16

# 说完再译：识别结果连续这么多秒没有新进展，视为对方说完一句/一段，整段翻译并显示
TURN_PAUSE_SECONDS = 1.2


def cpu_threads():
    cores = os.cpu_count() or 4
    return 3 if cores >= 8 else 2
