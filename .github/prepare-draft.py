"""Create or resume a release draft for a tested commit. Never publish or tag."""
import json
import os
from pathlib import Path
import re
import subprocess


def api(path, data=None):
    cmd = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"]
    if data is not None:
        cmd.extend(["--method", "POST", "--input", "-"])
    return json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode() if data else None))


def app_version(source):
    return re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', source, re.M)[1]


def release_notes(version):
    intro = Path(".github/release-notes.md").read_text(encoding="utf-8").strip()
    if intro.splitlines()[0] != f"## What’s new in {version}":
        raise ValueError("Update .github/release-notes.md for this version")
    repo = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"
    link = f"{repo}/releases/download/v{version}"
    return f"""{intro}

### Download Sonaform

- [Windows setup]({link}/Sonaform-{version}-windows-x64-setup.exe) · Run the installer, then open Sonaform from Start.
- [Mac with Apple silicon]({link}/Sonaform-{version}-macos-arm64.dmg) · [Mac with Intel]({link}/Sonaform-{version}-macos-x86_64.dmg) · Drag Sonaform to Applications.
- [Ubuntu package]({link}/sonaform_{version}_amd64.deb) · In the download folder, run `sudo apt install ./sonaform_{version}_amd64.deb`.

Windows and macOS may warn you or block apps without verified publisher signatures. Mac builds are experimental and lack Apple notarization. Follow your device’s security policy.

[Code signing policy]({repo}/blob/main/docs/signing.md) · [Checksums]({link}/SHA256SUMS.txt) · [Help]({repo}/blob/main/docs/help.md)
"""


def main():
    sha = os.environ["GITHUB_SHA"]
    version = app_version(Path("sona/runtime.py").read_text(encoding="utf-8"))
    tag = f"v{version}"
    if os.environ["MODE"] == "plan":
        if os.environ["GITHUB_EVENT_NAME"] == "push":
            previous = api(f"contents/sona/runtime.py?ref={os.environ['BEFORE']}")
            import base64
            if app_version(base64.b64decode(previous["content"]).decode()) == version:
                print("No version change")
                return
        release_notes(version)
        latest = api("releases/latest")["tag_name"]
        if tuple(map(int, version.split("."))) <= tuple(map(int, latest.removeprefix("v").split("."))):
            raise ValueError("Choose a version newer than the published release")
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("prepare=true", file=output)
        return

    if os.environ["MODE"] != "draft" or os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Only main builds can prepare drafts")
    matches = [r for r in api("releases?per_page=100") if r["tag_name"] == tag]
    if len(matches) > 1:
        raise ValueError("Multiple drafts for this version")
    if any(ref["ref"] == f"refs/tags/{tag}" for ref in api(f"git/matching-refs/tags/{tag}")):
        raise ValueError("The version is already tagged")
    draft = matches[0] if matches else api("releases", {
        "tag_name": tag, "name": f"Sonaform {version}", "target_commitish": sha,
        "draft": True, "body": release_notes(version),
    })
    if not draft["draft"] or draft["target_commitish"] != sha or draft["tag_name"] != tag:
        raise ValueError("Release does not match this commit")
    with open(os.environ["GITHUB_ENV"], "a") as env:
        print(f"DRAFT_ID={int(draft['id'])}", file=env)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(f"[Review the {tag} draft]({draft['html_url']}). Check all files, sign the checksums "
              "and add signed APT metadata before manually publishing.", file=summary)


if __name__ == "__main__":
    main()
