"""Build an unsigned Partner Center upload or an explicitly marked validation package."""
from hashlib import file_digest
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape, quoteattr

from PIL import Image

sys.path.insert(0, str(Path.cwd()))
from sona.runtime import VERSION


def identity(mode):
    if mode == "validation":
        return "Sonaform.Validation", "CN=Sonaform Validation", "Sonaform Validation"
    if mode != "submission":
        raise ValueError("Select validation or submission")
    fields = tuple(os.environ.get(k, "").strip() for k in
                   ("STORE_NAME", "STORE_PUBLISHER", "STORE_DISPLAY_NAME"))
    if not all(fields) or not fields[1].startswith("CN=") or fields[0] == "Sonaform.Validation":
        raise ValueError("Copy the three identity fields from Partner Center before submitting")
    return fields


def manifest(mode):
    name, publisher, display = identity(mode)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
 xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
 xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
 IgnorableNamespaces="uap rescap">
  <Identity Name={quoteattr(name)} Publisher={quoteattr(publisher)} Version="{VERSION}.0" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>Sonaform</DisplayName>
    <PublisherDisplayName>{escape(display)}</PublisherDisplayName>
    <Logo>Assets\\Logo50.png</Logo>
  </Properties>
  <Resources><Resource Language="en-US"/></Resources>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Applications>
    <Application Id="Sonaform" Executable="App\\Sonaform.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Sonaform" Description="Search your recordings and save transcripts or subtitles."
       Square150x150Logo="Assets\\Logo150.png" Square44x44Logo="Assets\\Logo44.png" BackgroundColor="transparent"/>
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust"/></Capabilities>
</Package>
"""


def digest(path):
    with path.open("rb") as data:
        return file_digest(data, "sha256").digest()


def build(mode):
    xml = manifest(mode)
    sdk = Path(os.environ["ProgramFiles(x86)"]) / "Windows Kits/10/bin"
    tool = max(sdk.glob("10.0.*/x64/makeappx.exe"), default=None,
               key=lambda p: tuple(map(int, p.parents[1].name.split("."))))
    if tool is None:
        # Microsoft.Windows.SDK.BuildTools also ships a standalone x64 tool.
        tool = Path(os.environ.get("SONAFORM_MAKEAPPX", ""))
        if not tool.is_absolute() or tool.name.lower() != "makeappx.exe" or not tool.is_file():
            raise RuntimeError("Install the Windows SDK or set SONAFORM_MAKEAPPX to its x64 MakeAppx.exe")
    dest = Path(f"build/store/Sonaform-{VERSION}-x64-{mode}.msix").absolute()
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "package"
        unpacked = Path(tmp) / "test"
        shutil.copytree("dist/Sonaform", root / "App")
        (root / "Assets").mkdir()
        with Image.open("build/icons/Sonaform.png") as image:
            for size in (44, 50, 150):
                image.resize((size, size), Image.Resampling.LANCZOS).save(root / f"Assets/Logo{size}.png")
        (root / "AppxManifest.xml").write_text(xml, encoding="utf-8")
        subprocess.run([tool, "pack", "/o", "/d", root, "/p", dest], check=True)
        subprocess.run([tool, "unpack", "/p", dest, "/d", unpacked], check=True)
        for item in (root / "App").rglob("*"):
            if item.is_file() and digest(item) != digest(unpacked / item.relative_to(root)):
                raise RuntimeError(f"MSIX payload mismatch: {item.name}")
        subprocess.run([unpacked / "App/Sonaform.exe", "--self-test",
                        Path("docs/assets/speech.wav").absolute(), "base"], check=True, timeout=180)
    print(dest, digest(dest).hex())


if __name__ == "__main__":
    build(sys.argv[1])
