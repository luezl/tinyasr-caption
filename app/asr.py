import ctypes

from . import config

_dll = ctypes.CDLL(str(config.DLL_PATH))

_dll.tinyasr_load_file.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t]
_dll.tinyasr_load_file.restype = ctypes.c_void_p
_dll.tinyasr_set_threads.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
_dll.tinyasr_set_threads.restype = None
_dll.tinyasr_chunk_ms.argtypes = [ctypes.c_void_p]
_dll.tinyasr_chunk_ms.restype = ctypes.c_uint32
_dll.tinyasr_free.argtypes = [ctypes.c_void_p]
_dll.tinyasr_free.restype = None
_dll.tinyasr_session_new.argtypes = [
    ctypes.c_void_p,
    ctypes.c_char_p,
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_int,
    ctypes.c_char_p,
    ctypes.c_size_t,
]
_dll.tinyasr_session_new.restype = ctypes.c_void_p
_dll.tinyasr_session_push.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_size_t]
_dll.tinyasr_session_push.restype = ctypes.c_char_p
_dll.tinyasr_session_finish.argtypes = [ctypes.c_void_p]
_dll.tinyasr_session_finish.restype = ctypes.c_char_p
_dll.tinyasr_session_free.argtypes = [ctypes.c_void_p]
_dll.tinyasr_session_free.restype = None


def _err_text(buf):
    return buf.value.decode("utf-8", "replace")


def load_model(lang, threads):
    err = ctypes.create_string_buffer(512)
    path = config.ASR_MODELS[lang]
    ptr = _dll.tinyasr_load_file(str(path).encode("utf-8"), str(config.VAD_PATH).encode("utf-8"), err, len(err))
    if not ptr:
        raise RuntimeError("语音模型加载失败: " + _err_text(err))
    _dll.tinyasr_set_threads(ptr, threads)
    return ptr


def chunk_ms(model):
    return int(_dll.tinyasr_chunk_ms(model)) or 320


def free_model(model):
    _dll.tinyasr_free(model)


def session_new(model, lang, beam=4, low_cpu=1):
    err = ctypes.create_string_buffer(512)
    sess = _dll.tinyasr_session_new(model, lang.encode("utf-8"), None, beam, low_cpu, err, len(err))
    if not sess:
        raise RuntimeError("识别会话创建失败: " + _err_text(err))
    return sess


def session_push(sess, pcm):
    pcm = _as_f32(pcm)
    return _dll.tinyasr_session_push(sess, pcm.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), len(pcm))


def session_finish(sess):
    return _dll.tinyasr_session_finish(sess)


def session_free(sess):
    _dll.tinyasr_session_free(sess)


def _as_f32(pcm):
    import numpy as np

    return np.ascontiguousarray(pcm, dtype=np.float32)
