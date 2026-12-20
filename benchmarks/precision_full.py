"""Cohere Transcribe 2B ONNX Q4 with the shared Nano waveform frontend."""
import numpy as np


class Full:
    def __init__(self, path, frontend, threads):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        cfg = ort.SessionOptions()
        cfg.intra_op_num_threads = threads
        cfg.inter_op_num_threads = 1
        cfg.add_session_config_entry("session.intra_op.allow_spinning", "0")

        def session(file):
            return ort.InferenceSession(str(file), sess_options=cfg,
                                        providers=["CPUExecutionProvider"])

        self.tokens = Tokenizer.from_file(str(path/"tokenizer.json"))
        self.prep = session(frontend/"preprocessor.onnx")
        self.enc = session(path/"onnx/encoder_model_q4.onnx")
        self.dec = session(path/"onnx/decoder_model_merged_q4.onnx")
        self.cache = self.dec.get_inputs()[2:]
        assert len(self.cache) == 32
        assert [x.name.replace("present.", "past_key_values.") for x in
                self.dec.get_outputs()[1:]] == [x.name for x in self.cache]

    def transcribe(self, x, lang):
        features, = self.prep.run(None, {"waveform": x[None, :]})
        hidden, = self.enc.run(["last_hidden_state"], {"input_features": features})
        prompt = ["▁", "<|startofcontext|>", "<|startoftranscript|>", "<|pnc|>",
                  "<|verbatim|>", f"<|{lang}|>"]
        ids = [self.tokens.token_to_id(piece) for piece in prompt]
        assert ids[:4] == [13764, 7, 4, 5] and None not in ids
        feeds = {v.name: np.empty((1, v.shape[1], 0, 128), np.float32) for v in self.cache}
        feeds["encoder_hidden_states"] = hidden
        out = []
        for _ in range(512-len(prompt)):
            feeds["input_ids"] = np.array([ids], dtype=np.int64)
            logits, *kv = self.dec.run(None, feeds)
            token = int(logits[0, -1].argmax())
            if token == 3:
                return self.tokens.decode(out, skip_special_tokens=True).strip()
            out.append(token)
            ids = [token]
            for spec, tensor in zip(self.cache, kv):
                if tensor.size:
                    feeds[spec.name] = tensor
        raise RuntimeError("Decoder reached its token cap")
