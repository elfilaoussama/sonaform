"""Build source and executable-preserving online setup archives."""
import hashlib
from pathlib import Path
import plistlib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from PIL import Image

release = Path("release")
release.mkdir(exist_ok=True)
version = plistlib.loads(Path("packaging/Info.plist").read_bytes())["CFBundleVersion"]


def pack(label, files):
    output = release / f"Sonaform-{version}-{label}.zip"
    with ZipFile(output, "w") as archive:
        for path, name in files:
            item = ZipInfo("Sonaform/" + name)
            item.create_system = 3
            item.external_attr = (0o100755 if name.endswith(".command") else 0o100644) << 16
            data = path.read_bytes()
            if name.endswith(".command"):
                data = data.replace(b"\r\n", b"\n")
            archive.writestr(item, data, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    print(output, digest)


with Image.open("build/icons/Sonaform.png") as art:
    art.save("build/icons/Sonaform.icns")
mac = [Path(f) for f in ("packaging/Install Sonaform.command", "packaging/Info.plist",
                         "build/icons/Sonaform.icns", "requirements.txt", "tests/fixtures/speech.wav")]
files = [(p, p.name) for p in mac]
files.extend((p, p.as_posix()) for p in Path("sona").glob("*")
             if p.is_file() and p.suffix in {".py", ".qss", ".svg"})
files.extend((p, "licenses/" + p.name) for p in Path("packaging/licenses").glob("*.txt"))
pack("macos-online-setup", files)

notices = [p for p in Path("build/notices").rglob("*") if p.is_file()]
pack("notices", [(p, p.relative_to("build").as_posix()) for p in notices])

# Package just the public project files. Local notes, recordings and experiment
# outputs can exist beside the code even when they are ignored by Git.
source = [Path(p) for p in (".gitignore", "requirements.txt", "build-requirements.txt",
          "LICENSE", ".gitattributes", "CONTRIBUTING.md", "README.md", "preview.png",
          "desktop.py", "Sonaform.spec", "Sona.cmd", "setup.cmd",
          "docs/getting-started.md", "docs/help.md", "docs/development.md",
          "benchmarks/README.md", "tests/fixtures/speech.wav", "tests/run.ps1",
          "packaging/Info.plist", "packaging/Install Sonaform.command", "packaging/setup.nsi")]
for pattern in ("sona/*.py", "sona/*.qss", "sona/*.svg", "tests/*.py", "packaging/*.py",
                "packaging/licenses/*.txt", "benchmarks/*.py", ".github/workflows/*.yml",
                ".github/ISSUE_TEMPLATE/*.md"):
    source.extend(sorted(p for p in Path(".").glob(pattern) if p.is_file()))
pack("source", [(p, p.as_posix()) for p in source])
