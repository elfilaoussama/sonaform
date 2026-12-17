"""Combine the two tested native builds into one offline macOS installer."""
import hashlib
from pathlib import Path
import platform
import plistlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sona.runtime import VERSION

ARCHES = ("arm64", "x86_64")


def distribution():
    doc = ET.Element("installer-gui-script", minSpecVersion="2")
    ET.SubElement(doc, "title").text = "Sonaform"
    ET.SubElement(doc, "options", customize="never", hostArchitectures=",".join(ARCHES))
    ET.SubElement(doc, "domains", enable_anywhere="false", enable_localSystem="true",
                  enable_currentUserHome="false")
    allowed = ET.SubElement(ET.SubElement(doc, "volume-check"), "allowed-os-versions")
    ET.SubElement(allowed, "os-version", min="14.0")
    outline = ET.SubElement(doc, "choices-outline")
    for arch in ARCHES:
        ET.SubElement(outline, "line", choice=arch)
        identifier = "app.sonaform.desktop." + arch.replace("_", "-")
        choice = ET.SubElement(doc, "choice", id=arch, visible="false",
                               selected=f"system.sysctl('hw.machine') == '{arch}'")
        ET.SubElement(choice, "pkg-ref", id=identifier)
        ET.SubElement(doc, "pkg-ref", id=identifier, version=VERSION).text = f"{arch}.pkg"
    return ET.ElementTree(doc)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def component(folder, stage, arch):
    archive = folder / f"Sonaform-{VERSION}-{arch}.zip"
    expected = archive.with_suffix(".zip.sha256").read_text("ascii").strip()
    if expected != f"{digest(archive)}  {archive.name}":
        raise ValueError(f"Invalid {arch} archive")
    dest = stage / arch
    subprocess.run(["ditto", "-x", "-k", archive, dest], check=True)
    app = dest / "Sonaform.app"
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info.get("CFBundleShortVersionString") != VERSION or info.get("CFBundleExecutable") != "Sonaform":
        raise ValueError("Unexpected app or release version")
    for binary in ("Sonaform", "UpdateMac"):
        subprocess.run(["lipo", "-verify_arch", arch, app / "Contents/MacOS" / binary], check=True)
    subprocess.run(["pkgbuild", "--component", app, "--install-location", "/Applications",
                    "--identifier", "app.sonaform.desktop." + arch.replace("_", "-"),
                    "--version", VERSION, stage / f"{arch}.pkg"], check=True)


def assemble(folder, output):
    if sys.platform != "darwin" or platform.machine() not in ARCHES:
        raise RuntimeError("Run the final installer build on macOS")
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"Sonaform-{VERSION}-macos.pkg"
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        for arch in ARCHES:
            component(folder, stage, arch)
        xml = stage / "Distribution.xml"
        distribution().write(xml, encoding="utf-8", xml_declaration=True)
        package = stage / target.name
        subprocess.run(["productbuild", "--distribution", xml, "--package-path", stage,
                        package], check=True)
        choices = plistlib.loads(subprocess.check_output(
            ["/usr/sbin/installer", "-showChoiceChangesXML", "-pkg", package, "-target", "/"]))
        selected = [c["choiceIdentifier"] for c in choices
                    if c["choiceAttribute"] == "selected" and int(c["attributeSetting"]) == 1]
        if selected != [platform.machine()]:
            raise ValueError(f"Incorrect installer selection: {selected}")
        package.replace(target)
    target.with_suffix(".pkg.sha256").write_text(f"{digest(target)}  {target.name}\n", "ascii")
    return target


if __name__ == "__main__":
    print(assemble(ROOT / "build/mac", ROOT / "release"))
