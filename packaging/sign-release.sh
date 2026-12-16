#!/usr/bin/env bash
# Run in the release directory. Pass the local key fingerprint as the only argument.
set -euo pipefail
export LC_ALL=C
key=${1:?Expected a signing key fingerprint}
[[ "$key" =~ ^[A-F0-9]{40}$ ]]
[[ $(grep -c '  sonaform_.*_amd64.deb$' SHA256SUMS.txt) == 1 ]]
deb=$(awk '/  sonaform_.*_amd64.deb$/ {print $2}' SHA256SUMS.txt)
[[ $deb =~ ^sonaform_[0-9]+\.[0-9]+\.[0-9]+_amd64\.deb$ ]]
grep -F "  $deb" SHA256SUMS.txt | sha256sum -c -
test "$(dpkg-deb -f "$deb" Package)" = "sonaform"
test "$(dpkg-deb -f "$deb" Architecture)" = "amd64"
test "sonaform_$(dpkg-deb -f "$deb" Version)_amd64.deb" = "$deb"
out=$(mktemp -d)
trap 'rm -f "$out/Packages" "$out/Packages.gz" && rmdir "$out"' EXIT
apt-ftparchive packages "$deb" > "$out/Packages"
grep -Fx "Filename: $deb" "$out/Packages"
gzip -n -c "$out/Packages" > "$out/Packages.gz"
apt-ftparchive -o APT::FTPArchive::Release::Origin=Sonaform \
  -o APT::FTPArchive::Release::Label=Sonaform \
  -o APT::FTPArchive::Release::Architectures=amd64 release "$out" > Release
cp "$out/Packages" "$out/Packages.gz" .
gpg --armor --export "$key" > sonaform.asc
test -s sonaform.asc
# With --passphrase-fd, read once from a private pipe. Interactive signing uses pinentry.
args=(--yes --local-user "$key" --digest-algo SHA256)
if [[ ${2:-} == --passphrase-fd ]]; then
  IFS= read -rs password
  args+=(--batch --pinentry-mode loopback --passphrase-fd 0)
fi
sign() {
  if [[ -v password ]]; then
    printf '%s\n' "$password" | gpg "${args[@]}" "$@"
  else
    gpg "${args[@]}" "$@"
  fi
}
sign --clearsign -o InRelease Release
sign --armor --detach-sign -o Release.gpg Release
sign --armor --detach-sign -o SHA256SUMS.txt.asc SHA256SUMS.txt
unset password
gpg --verify InRelease
gpg --verify Release.gpg Release
gpg --verify SHA256SUMS.txt.asc SHA256SUMS.txt
