"""Sign a reviewed local package set. Read a hex Ed25519 seed only from stdin."""
import argparse
import json
from pathlib import Path
import sys
from time import time

from nacl.signing import SigningKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sona.delivery import PUBLIC_KEY, PACKAGE, canonical, content_digest, digest, version
from sona.runtime import VERSION


def sign(folder, platform, key, base=None):
    if key.verify_key.encode().hex() != PUBLIC_KEY:
        raise ValueError("The signing key doesn't match the desktop app")
    if platform == "linux":
        deb = folder / f"sonaform_{VERSION}_amd64.deb"
        assets = [dict(Type="Full", Version=VERSION, FileName=deb.name, PackageId=PACKAGE,
                       Size=deb.stat().st_size, SHA256=digest(deb))]
        content = ""
    else:
        index = json.loads((folder / f"releases.{platform}.json").read_bytes())
        assets = [a for a in index["Assets"] if a["Version"] == VERSION
                  and (a["Type"] == "Full" or base)]
        assets.sort(key=lambda a: a["Type"] != "Full")
        if [a["Type"] for a in assets] != (["Full", "Delta"] if base else ["Full"]):
            raise ValueError("Unexpected package selection")
        for a in assets:
            path = folder / a["FileName"]
            if (path.resolve().parent != folder.resolve() or a["PackageId"] != PACKAGE
                    or digest(path) != a["SHA256"].lower() or path.stat().st_size != a["Size"]):
                raise ValueError("Invalid build output")
        content = content_digest(folder / assets[0]["FileName"])
    if base and version(base, True) >= version(VERSION, True):
        raise ValueError("Delta requires an older version")
    issued = int(time())
    release = dict(version=VERSION, channel=platform, assets=assets, base=base,
                   issued=issued, expires=issued + 365 * 86400, content=content)
    signature = key.sign(canonical(release)).signature.hex()
    path = folder / f"Sonaform-{platform}.json"
    path.write_bytes(canonical(dict(release=release, signature=signature)))
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("platform", choices=["win", "osx-arm64", "osx-x86_64", "linux"])
    parser.add_argument("--base")
    args = parser.parse_args()
    sign(args.folder, args.platform, SigningKey(bytes.fromhex(input().strip())), args.base)
