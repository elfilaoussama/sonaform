"""Create native installation media from the tested one-directory build."""
import hashlib
from pathlib import Path
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path.cwd()))
from sona.runtime import VERSION

OUTPUT = Path("release").resolve()
APP = Path("dist/Sonaform")
OUTPUT.mkdir(exist_ok=True)


def run(*args):
    subprocess.run(args, check=True)


def bundle(channel, source, icon):
    import json
    tool = ([str(Path(os.environ["DOTNET_ROOT"]) / "dotnet.exe"), os.environ["VPK_DLL"]]
            if os.environ.get("VPK_DLL") else ["vpk"])
    output = Path("build/velopack") / channel
    output.mkdir(parents=True, exist_ok=True)
    run(*tool, "pack", "-u", "SonaformDesktop", "-v", VERSION, "-p", source,
        "--packTitle", "Sonaform", "--packAuthors", "Sonaform", "--channel", channel,
        "--runtime", "win-x64" if channel == "win" else channel.replace("x86_64", "x64"),
        "--mainExe", "Sonaform.exe" if channel == "win" else "Sonaform",
        "-i", icon, "--delta", "BestSpeed", "-o", output)
    index = output / f"releases.{channel}.json"
    shutil.copy2(index, OUTPUT)
    for asset in json.loads(index.read_bytes())["Assets"]:
        if asset["Version"] == VERSION:
            shutil.copy2(output / asset["FileName"], OUTPUT)
    return output


def windows():
    folder = bundle("win", APP, "build/icons/Sonaform.ico")
    dest = OUTPUT / f"Sonaform-{VERSION}-windows-x64-setup.exe"
    shutil.copy2(folder / "SonaformDesktop-win-Setup.exe", dest)
    return dest


def linux(stage):
    if platform.machine() != "x86_64":
        raise RuntimeError("This Debian package targets amd64")
    output = OUTPUT / f"sonaform_{VERSION}_amd64.deb"
    (stage / "DEBIAN").mkdir()
    (stage / "DEBIAN/control").write_text(f"""Package: sonaform
Version: {VERSION}
Section: sound
Priority: optional
Architecture: amd64
Maintainer: Sonaform
Depends: libc6 (>= 2.35), libstdc++6, libgl1, libegl1, libdbus-1-3, libfontconfig1, libglib2.0-0, libx11-6, libx11-xcb1, libxrender1, libxext6, libxkbcommon0, libxkbcommon-x11-0, libxcb1, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-util1, libxcb-xkb1, libxcb-randr0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-xfixes0, libxcb-render0, libxcb-xinerama0, libx11-data, libsm6, libice6, libgomp1, zlib1g
Description: Offline audio and video transcription
 Sonaform includes a desktop editor, subtitle export and two offline speech models.
""")
    shutil.copytree(APP, stage / "opt/sonaform", symlinks=True)
    binary = stage / "usr/bin/sonaform"
    binary.parent.mkdir(parents=True)
    binary.symlink_to("/opt/sonaform/Sonaform")
    icon = stage / "usr/share/icons/hicolor/256x256/apps/sonaform.png"
    icon.parent.mkdir(parents=True)
    shutil.copyfile("build/icons/sonaform-256.png", icon)
    desktop = stage / "usr/share/applications/sonaform.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("""[Desktop Entry]
Type=Application
Name=Sonaform
Comment=Transcribe audio and video offline
Icon=sonaform
Exec=/opt/sonaform/Sonaform %f
Terminal=false
Categories=AudioVideo;Audio;
""")
    run("dpkg-deb", "--root-owner-group", "-Zgzip", "-z4", "--build", stage, output)
    return output


def mac(stage):
    dest = OUTPUT / f"Sonaform-{VERSION}-macos-{platform.machine()}.dmg"
    channel = f"osx-{platform.machine()}"
    folder = bundle(channel, "dist/Sonaform.app", "build/icons/Sonaform.icns")
    run("ditto", "-x", "-k", next(folder.glob("*-Portable.zip")), stage)
    if not (stage / "Sonaform.app/Contents/MacOS/UpdateMac").is_file():
        raise RuntimeError("Missing Mac update helper")
    (stage / "Applications").symlink_to("/Applications")
    # macOS runners can briefly hold the volume busy after copying the app.
    for attempt in range(3):
        proc = subprocess.run(["hdiutil", "create", "-ov", "-volname", "Sonaform",
                               "-srcfolder", stage, "-format", "UDZO", dest],
                              stderr=subprocess.PIPE, text=True)
        if proc.returncode == 0:
            break
        print(proc.stderr, file=sys.stderr)
        if "Resource busy" not in proc.stderr or attempt == 2:
            proc.check_returncode()
        time.sleep(5 * (attempt + 1))
    run("hdiutil", "verify", dest)
    return dest


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        if sys.platform == "win32":
            output = windows()
        elif sys.platform == "darwin":
            output = mac(Path(tmp))
        else:
            output = linux(Path(tmp))
    with output.open("rb") as data:
        checksum = hashlib.file_digest(data, "sha256").hexdigest()
    print(output, checksum)
    output.with_name(output.name + ".sha256").write_text(f"{checksum}  {output.name}\n", encoding="ascii")
