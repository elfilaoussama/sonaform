# Code signing policy

[Install Sonaform](getting-started.md) · [Downloads](https://github.com/elfilaoussama/sonaform/releases/latest) · [Privacy](#privacy)

## What you can verify today

Starting with version 1.1.0 the project signs the list of installer checksums and the Ubuntu repository index with its own OpenPGP key. Windows setup has no verified publisher signature. The Mac downloads have no Developer ID signature or Apple notarization. Your operating system may block them. Follow your device’s security policy.

**Sonaform Release Signing** · expires December 15, 2028

```text
CE88 1F21 7608 9872 A50F  C23A 7B76 C2EF 8A1B BBCD
```

Get the [public key](../packaging/sonaform.asc), [checksum list](https://github.com/elfilaoussama/sonaform/releases/latest/download/SHA256SUMS.txt) and [signature](https://github.com/elfilaoussama/sonaform/releases/latest/download/SHA256SUMS.txt.asc). For the Mac 1.1.1 installers, use the [1.1.1 checksum list](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.1/SHA256SUMS.txt) and its [matching signature](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.1/SHA256SUMS.txt.asc). With GnuPG installed, run these commands in the download folder.

```sh
gpg --show-keys --fingerprint sonaform.asc
gpg --dearmor --output sonaform.gpg sonaform.asc
gpgv --keyring ./sonaform.gpg SHA256SUMS.txt.asc SHA256SUMS.txt
```

Compare the fingerprint with a copy you trust before relying on the key. If the signature is good, [compare your installer’s SHA-256](development.md#checking-a-download) with the signed list. Stop if either check fails. The key identifies the project and does not verify the legal identity of a Windows or Mac publisher.

## Ubuntu updates through APT

For Ubuntu 22.04 on Intel or AMD 64-bit computers. This optional setup gives APT permission to use the Sonaform repository. The key is scoped to this source. The [standalone download](getting-started.md#ubuntu) also works.

```sh
(
  set -eu
  base=https://github.com/elfilaoussama/sonaform/releases/latest/download
  key=$(mktemp)
  trap 'rm -f "$key"' EXIT
  curl -fsSL "$base/sonaform.asc" -o "$key"
  fingerprints=$(gpg --batch --with-colons --show-keys "$key" | awk -F: '$1 == "fpr" {print $10}')
  test "$fingerprints" = CE881F2176089872A50FC23A7B76C2EF8A1BBBCD
  sudo install -d -m 0755 /etc/apt/keyrings
  sudo install -m 0644 "$key" /etc/apt/keyrings/sonaform.asc
  echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/sonaform.asc] $base/ ./" |
    sudo tee /etc/apt/sources.list.d/sonaform.list
  sudo apt update
  sudo apt install sonaform
)
```

To stop using this source, remove `/etc/apt/sources.list.d/sonaform.list` and `/etc/apt/keyrings/sonaform.asc`, then run `sudo apt update`. Remove the app separately with `sudo apt remove sonaform`.

## Release review

[elfilaoussama](https://github.com/elfilaoussama) maintains the repository, reviews outside contributions and approves releases. Release builds must come from reviewed project source. Before approving a signature, the maintainer checks the commit, the package version, the build results and the list of files. Third-party libraries retain their own licenses and signatures.

## Privacy

Starting with version 1.1.1, direct downloads check GitHub for new releases once a day while open. This sends an ordinary web request with a generic app name. It excludes file names, transcripts, recordings, device identifiers and the installed version. In 1.2.0, open **Updates** and turn off **Check for updates automatically** to disable background checks. Background downloads and installation on exit are opt-in. The app checks a signed release manifest and verifies the downloaded files before offering installation. The update key is separate from the operating system’s publisher identity. Manual checks contact GitHub on request.

Sonaform processes audio and video on your computer. It does not send recordings, transcripts or vocabulary hints to a transcription service. The two supplied models work offline. Additional model downloads and repairs contact [Hugging Face](https://huggingface.co/privacy). Downloading a release or checking APT for updates contacts [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement). These services receive ordinary request information such as an IP address and the requested file. Exports go to the location you choose.
