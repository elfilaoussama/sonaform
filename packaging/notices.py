"""Include license files from the runtime distributions in the frozen app."""
from importlib import metadata
from pathlib import Path
import shutil
import sys

out = Path("build/notices")
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile("LICENSE", out / "Sonaform.txt")
index = ["Sonaform third-party components", "",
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
