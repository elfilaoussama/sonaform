#!/bin/bash
# User-local, online setup for Intel and Apple silicon Macs.
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -s)" != Darwin ]] || (( $(sw_vers -productVersion | cut -d. -f1) < 14 )); then
    echo "Sonaform requires macOS 14 or later."
    exit 1
fi
case "$(uname -m)" in
    arm64) arch=aarch64
           hash=c021ce28988acbbfcb496e68cd9f2f6ba6401cc6d3292a5d25313873f825e002 ;;
    x86_64) arch=x86_64
            hash=10423293b0b11ed019551a0cd3e5d6d66e2799fab25dd2403e1d63cc883eb671 ;;
    *) echo "Unsupported CPU." ; exit 1 ;;
esac

root="$HOME/Library/Application Support/Sonaform"
app="$HOME/Applications/Sonaform.app"
if [[ -e "$app" && ! -f "$app/Contents/Resources/sonaform-install" ]]; then
    echo "A different Sonaform.app is already installed. Move it before continuing."
    exit 1
fi
umask 022
mkdir -p "$root" "$HOME/Applications"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/uv.tar.gz" "$tmp/uv"; rmdir "$tmp" 2>/dev/null || true' EXIT
echo "Downloading and verifying the installer tools…"
tool="uv-$arch-apple-darwin"
curl --fail --silent --show-error --location --retry 3 \
    "https://github.com/astral-sh/uv/releases/download/0.9.8/$tool.tar.gz" -o "$tmp/uv.tar.gz"
echo "$hash  $tmp/uv.tar.gz" | shasum -a 256 -c -
tar -xzf "$tmp/uv.tar.gz" -C "$tmp" --strip-components=1 "$tool/uv"
export UV_PYTHON_INSTALL_DIR="$root/python" UV_CACHE_DIR="$root/cache" UV_NATIVE_TLS=true
echo "Preparing the private runtime and audio decoder…"
"$tmp/uv" venv --managed-python --python 3.12 --allow-existing "$root/env"
"$tmp/uv" pip install --only-binary :all: --python "$root/env/bin/python" -r requirements.txt
mkdir -p "$root/sona"
cp sona/*.py sona/*.qss sona/*.svg "$root/sona/"
cp -R licenses "$root/"
(
    cd "$root"
    "$root/env/bin/python" -Es -m sona.models tiny
    "$root/env/bin/python" -Es -m sona.models base
    "$root/env/bin/python" -Es -c 'from sona.__main__ import Window; import av, faster_whisper, onnxruntime'
)
echo "Testing offline recognition…"
"$root/env/bin/python" -Es -m sona.worker speech.wav tiny en 1
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp Sonaform.icns "$app/Contents/Resources/"
cp Info.plist "$app/Contents/"
cat > "$app/Contents/MacOS/Sonaform" <<'LAUNCH'
#!/bin/bash
cd "$HOME/Library/Application Support/Sonaform" || exit 1
exec ./env/bin/python -Es -m sona
LAUNCH
chmod 755 "$app/Contents/MacOS/Sonaform"
touch "$app/Contents/Resources/sonaform-install"
echo "Installed Sonaform in $HOME/Applications"
open "$app"
