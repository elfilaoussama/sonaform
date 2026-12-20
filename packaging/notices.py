"""Include license files from the runtime distributions in the frozen app."""
from importlib import metadata
from pathlib import Path
import shutil
import sys

out = Path("build/notices")
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile("LICENSE", out / "Sonaform.txt")
index = ["Sonaform third-party components", "",
         "Optional Cohere Transcribe 2 Nano by Cohere Labs. ONNX conversion by AugmentedHearing.",
         "See Cohere-NOTICE.txt and Cohere-Apache-2.0.txt.",
         "https://huggingface.co/AugmentedHearing/cohere-transcribe-2.0-nano-onnx", "",
         "Optional Moroccan Darija models by fihrIA lab, derived from Qwen3-ASR.",
         "Unmodified Q4_K_M weights and BF16 audio encoders, Apache License 2.0.",
         "https://huggingface.co/fihriaLab/fihrIA-ASR-0.6B-GGUF",
         "https://huggingface.co/fihriaLab/fihrIA-ASR-1.7B-GGUF",
         "https://huggingface.co/Qwen/Qwen3-ASR-0.6B",
         "https://huggingface.co/Qwen/Qwen3-ASR-1.7B",
         "See fihrIA-Apache-2.0.txt",
         "Optional llama.cpp CPU runtime by the ggml authors (MIT), build b13538.",
         "https://github.com/ggml-org/llama.cpp/releases/tag/b13538",
         "See llama.cpp-MIT.txt and LLVM-OpenMP.txt for the Windows runtime.", "",
         "Whisper weights: https://github.com/openai/whisper",
         "Conversion: https://huggingface.co/Systran/faster-whisper-base",
         "Qt for Python: https://code.qt.io/cgit/pyside/pyside-setup.git/",
         "Qt sources: https://download.qt.io/archive/qt/",
         "PyAV and FFmpeg: https://github.com/PyAV-Org/pyav-ffmpeg",
         "Silero VAD: https://github.com/snakers4/silero-vad", ""]
for pkg in sorted(metadata.distributions(), key=lambda p: p.name.lower()):
    index.append(f"{pkg.name} {pkg.version}  {pkg.metadata.get('Home-page') or ''}")
    for file in pkg.files or []:
        if any(word in file.name.lower() for word in ("license", "notice", "copying")):
            src = Path(pkg.locate_file(file))
            if not src.is_file() or src.suffix in {".py", ".pyc"}:
                continue
            dest = out / pkg.name / file.name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, dest)
for src in Path("packaging/licenses").glob("*.txt"):
    shutil.copyfile(src, out / src.name)
for src in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "lib/python3.12/LICENSE.txt"):
    if src.is_file():
        shutil.copyfile(src, out / "Python.txt")
(out / "components.txt").write_text("\n".join(index), encoding="utf-8")
