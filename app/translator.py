import re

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
