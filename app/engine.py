import itertools
import json
import pathlib
import queue
import re
import threading
import time
import wave

import numpy as np

from . import asr, config
from .translator import _log, create_translator

_seg_ids = itertools.count(1)


class Segment:
    __slots__ = ("id", "src", "tgt", "state", "tentative", "active", "ts")

    def __init__(self, src, tgt="", state="pending", tentative=False):
        self.id = next(_seg_ids)
        self.src = src
        self.tgt = tgt
        self.state = state
        self.tentative = tentative
        self.active = True
        self.ts = time.time()


class StreamView:
    def __init__(self, key, label, lang):
        self.key = key
        self.label = label
        self.lang = lang
        self.lock = threading.RLock()
        self.final = []
        self.tentative = []
        self.live_src = ""
        self.live_tgt = ""
        self.live_tgt_src = ""
        self.status = "idle"
        self.error = ""
        self.version = 0
        self.last_activity = 0.0
        self.last_voice_at = 0.0
        self.last_latency = 0.0
        self._live_req_text = ""
        self._live_req_time = 0.0
        self.frozen_text = ""

    def touch(self):
        self.version += 1

    def history(self):
        with self.lock:
            segs = self.final + self.tentative
            return [(s.src, s.tgt, s.state, s.ts) for s in segs]

    def snapshot(self):
        with self.lock:
            lines = []
            for seg in self.final[-3:]:
                lines.append((seg.src, seg.tgt, seg.state, False))
            for seg in self.tentative:
                lines.append((seg.src, seg.tgt, seg.state, True))
            return {
                "version": self.version,
                "status": self.status,
                "error": self.error,
                "lines": lines,
                "live_src": self.live_src,
                "live_tgt": self.live_tgt,
                "live_tgt_src": self.live_tgt_src,
                "needs_translate": self.lang != "zh",
                "last_activity": self.last_activity,
            }


def list_audio_sources():
    import soundcard as sc

    out = []
    try:
        default_spk = sc.default_speaker()
        default_id = str(default_spk.id) if default_spk is not None else None
    except Exception:
        default_id = None
    for spk in sc.all_speakers():
        name = spk.name
        if default_id is not None and str(spk.id) == default_id:
            name = name + "（默认）"
        out.append({"id": str(spk.id), "name": "系统声音 · " + name, "kind": "system", "default": str(spk.id) == default_id})
    try:
        default_mic = sc.default_microphone()
        default_mic_id = str(default_mic.id) if default_mic is not None else None
    except Exception:
        default_mic_id = None
    for mic in sc.all_microphones(include_loopback=False):
        name = mic.name
        if default_mic_id is not None and str(mic.id) == default_mic_id:
            name = name + "（默认）"
        out.append({"id": str(mic.id), "name": "麦克风 · " + name, "kind": "mic", "default": str(mic.id) == default_mic_id})
    return out


def _load_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == config.SR
        assert w.getnchannels() == 1
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return data.astype(np.float32) / 32768.0


def _resample(x, sr_from):
    if sr_from == config.SR:
        return x.astype(np.float32, copy=False)
    n = int(round(len(x) * config.SR / sr_from))
    xi = np.linspace(0, len(x) - 1, n)
    return np.interp(xi, np.arange(len(x)), x).astype(np.float32)


class CaptionEngine:
    def __init__(self, demo_wav=None):
        self.demo_wav = demo_wav
        self.views = {}
        self.models = {}
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.threads = []
        self.mt_queue = queue.Queue()
        self.translator = None
        self.mt_thread = None
        self.running = False
        self.threads_per_model = config.cpu_threads()
        self.live_translate = True
        self._turn_thread = threading.Thread(target=self._turn_loop, name="turn", daemon=True)
        self._turn_thread.start()

    # ---------- lifecycle ----------
    def start(self, remote_lang, self_lang, remote_source, self_source):
        self.stop()
        stop_event = threading.Event()
        self.stop_event = stop_event
        remote = StreamView("remote", "对方", remote_lang)
        own = StreamView("self", "我方", self_lang)
        self.views = {"remote": remote, "self": own}
        if self.mt_thread is None or not self.mt_thread.is_alive():
            self.mt_thread = threading.Thread(target=self._mt_loop, name="mt", daemon=True)
            self.mt_thread.start()
        remote.status = "loading"
        remote.touch()
        if self_source is not None:
            own.status = "loading"
            own.touch()
        else:
            own.status = "off"
            own.touch()
        jobs = []
        if remote_source is not None:
            jobs.append((remote, remote_lang, remote_source))
        if self_source is not None:
            jobs.append((own, self_lang, self_source))
        self.running = True
        for view, lang, source in jobs:
            t = threading.Thread(target=self._stream_main, args=(view, lang, source, stop_event), name="asr-" + view.key, daemon=True)
            t.start()
            self.threads.append(t)

    def stop(self):
        if not self.running and not self.threads:
            return
        self.running = False
        self.stop_event.set()
        for t in self.threads:
            t.join(timeout=4.0)
            if t.is_alive():
                _log("stream thread %s did not exit within 4s" % t.name)
        self.threads = []
        for view in self.views.values():
            with view.lock:
                if view.status not in ("error", "off"):
                    view.status = "stopped"
                view.live_src = ""
                view.live_tgt = ""
                for seg in view.tentative:
                    seg.active = False
                view.tentative = []
                view.touch()

    def clear(self):
        for view in self.views.values():
            with view.lock:
                view.final = []
                view.tentative = []
                view.live_src = ""
                view.live_tgt = ""
                view.touch()

    def shutdown(self):
        self.stop()
        with self.lock:
            for m in self.models.values():
                asr.free_model(m)
            self.models = {}
            if self.translator is not None:
                try:
                    self.translator.close()
                except Exception:
                    pass
                self.translator = None

    # ---------- models ----------
    def _ensure_model(self, lang):
        with self.lock:
            if lang not in self.models:
                self.models[lang] = asr.load_model(lang, self.threads_per_model)
            return self.models[lang]

    def _ensure_translator(self):
        if self.translator is None:
            self.translator = create_translator(threads=config.cpu_threads())
        return self.translator

    # ---------- translation worker ----------
    def _mt_loop(self):
        while True:
            item = self.mt_queue.get()
            if item is None:
                continue
            kind, view, payload, lang, beam = item
            if kind == "seg":
                seg = payload
                if not seg.active:
                    continue
                try:
                    if lang == "zh":
                        tgt = seg.src
                    else:
                        t0 = time.perf_counter()
                        tgt = self._ensure_translator().translate(seg.src, beam=beam)
                        view.last_latency = time.perf_counter() - t0
                    with view.lock:
                        if seg.active:
                            seg.tgt = tgt
                            seg.state = "done"
                            view.touch()
                except Exception as exc:
                    with view.lock:
                        if seg.active:
                            seg.tgt = "（翻译失败：" + str(exc) + "）"
                            seg.state = "error"
                            view.touch()
            elif kind == "live":
                text = payload
                with view.lock:
                    if view.live_src != text:
                        continue
                try:
                    if lang == "zh":
                        tgt = text
                    else:
                        t0 = time.perf_counter()
                        tgt = self._ensure_translator().translate(text, beam=1)
                        view.last_latency = time.perf_counter() - t0
                except Exception:
                    continue
                with view.lock:
                    if view.live_src == text:
                        view.live_tgt = tgt
                        view.live_tgt_src = text
                        view.touch()
            elif kind == "warmup":
                try:
                    self._ensure_translator().translate("今日はいい天気ですね。", beam=1)
                except Exception:
                    pass

    def warmup_translation(self):
        self.mt_queue.put(("warmup", None, None, "ja", 1))

    # ---------- ASR stream ----------
    def _stream_main(self, view, lang, source, stop_event=None):
        stop_event = stop_event or self.stop_event
        session = None
        try:
            _log("stream %s: loading ASR model (%s)" % (view.key, lang))
            model = self._ensure_model(lang)
            _log("stream %s: model loaded, creating session" % view.key)
            session = asr.session_new(model, lang, beam=4, low_cpu=1)
            _log("stream %s: session ready, status=running" % view.key)
            with view.lock:
                view.status = "running"
                view.error = ""
                view.last_activity = 0.0
                view.touch()
            if self.demo_wav is not None:
                self._run_wav(view, session, model, self.demo_wav, stop_event)
            else:
                self._run_live(view, session, model, source, stop_event)
            raw = asr.session_finish(session)
            self._handle_events(view, lang, raw)
            self._finalize(view, lang)
        except Exception as exc:
            _log("stream %s failed: %r" % (view.key, exc))
            with view.lock:
                view.status = "error"
                view.error = str(exc)
                view.touch()
        finally:
            if session is not None:
                asr.session_free(session)
            with view.lock:
                if view.status != "error":
                    view.status = "stopped"
                view.touch()

    def _run_wav(self, view, session, model, path, stop_event):
        pcm = _load_wav(path)
        ms = asr.chunk_ms(model)
        chunk = int(config.SR * ms / 1000)
        t_next = time.monotonic()
        for i in range(0, len(pcm), chunk):
            if stop_event.is_set():
                break
            self._push(view, session, pcm[i:i + chunk])
            t_next += ms / 1000.0
            delay = t_next - time.monotonic()
            if delay > 0:
                stop_event.wait(delay)

    def _run_live(self, view, session, model, source, stop_event):
        import soundcard as sc

        if source["kind"] == "system":
            dev = sc.get_microphone(id=source["id"], include_loopback=True)
        else:
            dev = sc.get_microphone(id=source["id"])
        if dev is None:
            raise RuntimeError("找不到音频设备")
        ms = asr.chunk_ms(model)
        frames = int(config.SR * ms / 1000)
        channels = min(2, max(1, int(getattr(dev, "channels", 1) or 1)))
        with dev.recorder(samplerate=config.SR, channels=channels, blocksize=frames) as rec:
            while not stop_event.is_set():
                data = rec.record(numframes=frames)
                if data is None or len(data) == 0:
                    continue
                mono = data.mean(axis=1) if data.ndim == 2 else data
                self._push(view, session, mono)

    def _push(self, view, session, pcm):
        raw = asr.session_push(session, pcm)
        self._handle_events(view, view.lang, raw)

    def _handle_events(self, view, lang, raw):
        if not raw:
            return
        try:
            events = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            return
        for ev in events:
            typ = ev.get("type")
            if typ == "partial":
                words = ev.get("open", []) + ev.get("tail", [])
                text = "".join(w.get("text", "") for w in words).strip()
                self._on_partial(view, lang, text)
            elif typ == "commit":
                text = "".join(w.get("text", "") for w in ev.get("words", [])).strip()
                self._on_commit(view, lang, text)
            elif typ == "eou":
                pass

    # ---------- segmentation ----------
    _WORD_RE = re.compile(r"[0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff]")

    @classmethod
    def _has_text(cls, text):
        return bool(cls._WORD_RE.search(text))

    @staticmethod
    def _split_point(src):
        matches = list(config.SENTENCE_END_RE.finditer(src))
        if matches:
            return matches[-1].end()
        if len(src) > config.MAX_SEGMENT_CHARS:
            commas = list(config.COMMA_RE.finditer(src))
            if commas and commas[-1].end() > 10:
                return commas[-1].end()
            return config.MAX_SEGMENT_CHARS
        return None

    @staticmethod
    def _split_sentences(text):
        out = []
        start = 0
        for m in config.SENTENCE_END_RE.finditer(text):
            part = text[start:m.end()].strip()
            if part and CaptionEngine._has_text(part):
                out.append(part)
            start = m.end()
        rest = text[start:].strip()
        if rest and CaptionEngine._has_text(rest):
            out.append(rest)
        return out

    def _on_partial(self, view, lang, src):
        now = time.monotonic()
        with view.lock:
            view.last_activity = now
            rest = src
            prefix = view.frozen_text
            if prefix:
                if src.startswith(prefix):
                    rest = src[len(prefix):]
                else:
                    view.frozen_text = ""
                    rest = src
                    for seg in view.tentative:
                        seg.active = False
                    view.tentative = []
            if rest != view.live_src:
                view.live_src = rest
                view.touch()

    def _on_commit(self, view, lang, src):
        with view.lock:
            view.last_activity = time.monotonic()

    # ---------- 说完再译：停顿后整段发布 ----------
    def _turn_loop(self):
        while True:
            time.sleep(0.1)
            if not self.running:
                continue
            now = time.monotonic()
            for view in list(self.views.values()):
                if view.status != "running":
                    continue
                with view.lock:
                    live_text = view.live_src.strip()
                    has_live = bool(live_text) and CaptionEngine._has_text(live_text)
                    has_any = bool(view.tentative) or has_live
                    quiet = now - view.last_activity >= config.TURN_PAUSE_SECONDS
                if has_any and quiet:
                    self._publish_turn(view)

    def _split_long(self, text):
        parts = []
        rest = text.strip()
        while rest:
            if len(rest) <= config.MAX_SEGMENT_CHARS:
                parts.append(rest)
                break
            cut = self._split_point(rest)
            if cut is None or cut <= 0 or cut > len(rest):
                cut = config.MAX_SEGMENT_CHARS
            head, rest = rest[:cut].strip(), rest[cut:].strip()
            if head:
                parts.append(head)
        return parts

    def _publish_turn(self, view):
        lang = view.lang
        new_segs = []
        with view.lock:
            live_text = view.live_src.strip()
            if live_text and CaptionEngine._has_text(live_text):
                view.live_src = ""
                view.live_tgt = ""
                view.live_tgt_src = ""
                for part in self._split_long(live_text):
                    seg = Segment(part, tentative=True)
                    view.tentative.append(seg)
                    view.frozen_text += part
                    new_segs.append(seg)
                view.touch()
            elif view.live_src:
                view.live_src = ""
                view.live_tgt = ""
                view.live_tgt_src = ""
            if not new_segs and view.tentative and all(s.state != "pending" for s in view.tentative):
                src = "".join(s.src for s in view.tentative)
                tgt = "".join(s.tgt for s in view.tentative)
                view.tentative = []
                view.frozen_text = ""
                view.live_src = ""
                view.live_tgt = ""
                view.live_tgt_src = ""
                seg = Segment(src, tgt=tgt, state="done")
                view.final.append(seg)
                if len(view.final) > 100:
                    del view.final[:-100]
                view.touch()
        for seg in new_segs:
            self.mt_queue.put(("seg", view, seg, lang, 2))

    def _finalize(self, view, lang):
        seg = None
        with view.lock:
            parts = [s.src for s in view.tentative]
            for s in view.tentative:
                s.active = False
            live = view.live_src.strip()
            if live and CaptionEngine._has_text(live):
                parts.append(live)
            view.tentative = []
            view.frozen_text = ""
            view.live_src = ""
            view.live_tgt = ""
            view.live_tgt_src = ""
            src = "".join(parts)
            if src and CaptionEngine._has_text(src):
                seg = Segment(src)
                view.final.append(seg)
            view.touch()
        if seg is not None:
            self.mt_queue.put(("seg", view, seg, lang, 2))
