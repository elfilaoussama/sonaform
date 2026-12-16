"""Run from the project root in an isolated Python 3.12 build environment."""
import os
from pathlib import Path
import subprocess
import sys

python = sys.executable


def run(*command):
    subprocess.run(command, check=True, timeout=1800)


for name in ("tiny", "base"):
    run(python, "-m", "sona.models", name)
# Source archives omit CI checks. GitHub builds must always run them.
if Path(".github/checks").is_dir() or os.environ.get("GITHUB_ACTIONS"):
    run(python, "-m", "unittest", "discover", "-s", ".github/checks", "-v")
run(python, "packaging/assets.py")
run(python, "packaging/notices.py")
run(python, "-m", "PyInstaller", "--noconfirm", "packaging/Sonaform.spec")
bin_path = {"darwin": "dist/Sonaform.app/Contents/MacOS/Sonaform",
            "win32": "dist/Sonaform/Sonaform.exe"}.get(sys.platform, "dist/Sonaform/Sonaform")
for name in ("tiny", "base"):
    run(str(Path(bin_path).absolute()), "--self-test", "docs/assets/speech.wav", name)
if sys.argv[1:2] == ["--store"]:
    run(python, "packaging/store.py", sys.argv[2])
else:
    run(python, "packaging/package.py")
