"""Create or resume a release draft for a tested commit. Never publish or tag."""
import json
import argparse
import hashlib
import sys
from pathlib import Path
import re
import subprocess


REPO = "elfilaoussama/sonaform"


def api(path, data=None):
    cmd = ["gh", "api", f"repos/{REPO}/{path}"]
    if data is not None:
        cmd.extend(["--method", "POST", "--input", "-"])
    return json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode() if data else None))


def app_version(source):
    return re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', source, re.M)[1]


def release_notes(version, previous_mac=None):
    intro = Path(".github/release-notes.md").read_text(encoding="utf-8").strip()
    if intro.splitlines()[0] != f"## What’s new in {version}":
        raise ValueError("Update .github/release-notes.md for this version")
    repo = f"https://github.com/{REPO}"
    link = f"{repo}/releases/download/v{version}"
    mac_version = previous_mac or version
    mac = f"{repo}/releases/download/v{mac_version}"
    mac_label = f"Mac {mac_version} (previous release)" if previous_mac else "Mac"
    mac_download = (f"[{mac_label}](https://elfilaoussama.github.io/sonaform/#downloads)"
                    if previous_mac and tuple(map(int, previous_mac.split("."))) <= (1, 1, 1)
                    else f"[{mac_label}]({mac}/Sonaform-{mac_version}-macos.pkg) · Open the installer and follow the steps.")
    return f"""{intro}

### Download Sonaform

- [Windows setup]({link}/Sonaform-{version}-windows-x64-setup.exe) · Run the installer, then open Sonaform from Start.
- {mac_download}
- [Ubuntu package]({link}/sonaform_{version}_amd64.deb) · In the download folder, run `sudo apt install ./sonaform_{version}_amd64.deb`.

Windows and macOS may warn you or block apps without verified publisher signatures. Mac builds are experimental and lack Apple notarization. Follow your device’s security policy.

[Code signing policy]({repo}/blob/main/docs/signing.md) · [Checksums]({link}/SHA256SUMS.txt) · [Help]({repo}/blob/main/docs/help.md)
"""


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def installers(version):
    return (f"Sonaform-{version}-windows-x64-setup.exe", f"sonaform_{version}_amd64.deb",
            f"Sonaform-{version}-macos.pkg")


def verify(folder, version, previous_mac=None):
    files = installers(version)
    if previous_mac:
        if (not re.fullmatch(r"\d+\.\d+\.\d+", previous_mac)
                or tuple(map(int, previous_mac.split("."))) >= tuple(map(int, version.split(".")))):
            raise ValueError("Specify an older public Mac release")
        if list(folder.glob("*.dmg")) or list(folder.glob("*.pkg")) or list(folder.glob("Sonaform-osx-*.json")):
            raise ValueError("Keep older Mac builds in their original release")
        files = files[:2]
    hashes = {name: checksum(folder / name) for name in files}
    manifest = folder / "SHA256SUMS.txt"
    if sorted(manifest.read_text("ascii").splitlines()) != sorted(
            f"{digest}  {name}" for name, digest in hashes.items()):
        raise ValueError("Installer checksums do not match")
    if (folder / "sonaform.asc").read_bytes() != Path("packaging/sonaform.asc").read_bytes():
        raise ValueError("Wrong release key")
    import gzip
    packages = (folder / "Packages").read_bytes()
    if gzip.decompress((folder / "Packages.gz").read_bytes()) != packages:
        raise ValueError("APT package list mismatch")
    for line in (f"SHA256: {hashes[files[1]]}", f"Filename: {files[1]}", f"Version: {version}"):
        if line.encode() not in packages.splitlines():
            raise ValueError("APT entry does not match this release")
    release = (folder / "Release").read_text("ascii")
    for name in ("Packages", "Packages.gz"):
        path = folder / name
        if not re.search(rf"^ +{checksum(path)} +{path.stat().st_size} +{re.escape(name)}$", release, re.M):
            raise ValueError("Invalid APT index")
    # Verify with a temporary keyring, independent of the user's default keyring.
    prefix = ["wsl", "-d", "Ubuntu-22.04", "-e"] if sys.platform == "win32" else []
    subprocess.run(prefix + ["bash", "-ec", """
set -eu
tmp=$(mktemp -d)
trap 'rm -f "$tmp/key.gpg" "$tmp/signed"; rmdir "$tmp"' EXIT
gpg --dearmor --output "$tmp/key.gpg" sonaform.asc
gpgv --keyring "$tmp/key.gpg" SHA256SUMS.txt.asc SHA256SUMS.txt
gpgv --keyring "$tmp/key.gpg" Release.gpg Release
gpgv --keyring "$tmp/key.gpg" --output "$tmp/signed" InRelease
cmp "$tmp/signed" Release
"""], cwd=folder, check=True)
    for name in ("SHA256SUMS.txt", "SHA256SUMS.txt.asc", "sonaform.asc", "Packages",
                 "Packages.gz", "Release", "Release.gpg", "InRelease"):
        hashes[name] = checksum(folder / name)
    # Every updater must receive only the files authenticated by its platform manifest.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sona.delivery import authenticate
    platforms = ("win", "linux") if previous_mac else ("win", "osx-arm64", "osx-x86_64", "linux")
    for platform in platforms:
        name = f"Sonaform-{platform}.json"
        data = authenticate((folder / name).read_bytes(), version, current="0.0.0", platform_id=platform)
        hashes[name] = checksum(folder / name)
        for asset in data["assets"]:
            path = folder / asset["FileName"]
            if platform == "linux" and path.name != files[1]:
                raise ValueError("Mismatched Ubuntu package")
            digest = checksum(path)
            if digest != asset["SHA256"].lower() or path.stat().st_size != asset["Size"]:
                raise ValueError("Update package does not match the signed manifest")
            hashes[path.name] = digest
    return hashes


def prepare(version, sha, previous_mac=None):
    tag = f"v{version}"
    latest = api("releases/latest")["tag_name"].removeprefix("v")
    if tuple(map(int, version.split("."))) <= tuple(map(int, latest.split("."))):
        raise ValueError("Release is not newer than the public version")
    if api("commits/main")["sha"] != sha:
        raise ValueError("Push the reviewed commit to main first")
    if any(ref["ref"] == f"refs/tags/{tag}" for ref in api(f"git/matching-refs/tags/{tag}")):
        raise ValueError("Tag already exists")
    if previous_mac:
        old = api(f"releases/tags/v{previous_mac}")
        assets = {a["name"] for a in old["assets"] if a["state"] == "uploaded" and a["size"] > 0}
        required = ({f"Sonaform-{previous_mac}-macos-{arch}.dmg" for arch in ("arm64", "x86_64")}
                    if tuple(map(int, previous_mac.split("."))) <= (1, 1, 1)
                    else set(installers(previous_mac)[2:]))
        if old["draft"] or old["prerelease"] or not required <= assets:
            raise ValueError("Prior Mac installers unavailable")
    matches = [r for r in api("releases?per_page=100") if r["tag_name"] == tag]
    if len(matches) > 1:
        raise ValueError("Multiple matching drafts")
    draft = matches[0] if matches else api("releases", {
        "tag_name": tag, "name": f"Sonaform {version}", "target_commitish": sha,
        "draft": True, "body": release_notes(version, previous_mac),
    })
    if not draft["draft"] or draft["target_commitish"] != sha or draft["tag_name"] != tag:
        raise ValueError("Draft does not match this commit")
    return draft


def stage(folder, draft, hashes):
    endpoint = f"releases/{int(draft['id'])}"
    for name, digest in hashes.items():
        state = api(endpoint)
        if not state["draft"] or state["target_commitish"] != draft["target_commitish"] or state["tag_name"] != draft["tag_name"]:
            raise ValueError("Draft changed during upload")
        if any(a["name"] == name and a["digest"] == f"sha256:{digest}" for a in state["assets"]):
            continue
        url = f"https://uploads.github.com/repos/{REPO}/{endpoint}/assets?name={name}"
        subprocess.run(["gh", "api", url, "-X", "POST", "-H", "Content-Type: application/octet-stream",
                        "--input", str(folder / name), "--silent"], check=True)
    result = api(endpoint)
    if not result["draft"] or {a["name"]: a["digest"] for a in result["assets"]} != {
            name: f"sha256:{digest}" for name, digest in hashes.items()}:
        raise ValueError("Draft files do not match the local release")
    print("Review before publication:", result["html_url"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--previous-mac", help="Explicitly retain both Mac downloads on an earlier release")
    parser.add_argument("--stage", action="store_true", help="Upload verified files to a draft")
    args = parser.parse_args()
    version = app_version(Path("sona/runtime.py").read_text(encoding="utf-8"))
    hashes = verify(args.folder.resolve(), version, args.previous_mac)
    print(f"Verified {len(hashes)} files for {version}")
    if args.stage:
        if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"]).strip():
            raise SystemExit("Working tree changes must be committed before staging")
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        stage(args.folder, prepare(version, sha, args.previous_mac), hashes)
