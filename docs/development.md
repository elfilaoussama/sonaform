# Developing Sonaform

For app setup and everyday use, see [Get started](getting-started.md). This guide covers the source tree, runtime behavior and packaging.

[Source checks](https://github.com/elfilaoussama/sonaform/actions/workflows/tests.yml) · [Contributing](CONTRIBUTING.md) · [Model comparisons](https://github.com/elfilaoussama/sonaform/blob/main/.github/checks/benchmarks/README.md)

## Local setup

The desktop uses Qt 6 through PySide6, [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for speech recognition and PyAV for decoding. Use Python 3.12 in a clean virtual environment on the target operating system.

```sh
python -m pip install -r requirements.txt
python -m sona.models tiny
python -m sona.models base
python -m sona
```

Prepare both models before running the tests. Some speech tests skip if a model is absent.

### Linux desktop libraries

On Ubuntu 22.04, these packages provide the display libraries used by the Qt desktop. The complete Debian dependency list is in [package.py](../packaging/package.py).

```sh
sudo apt update
sudo apt install libgl1 libegl1 libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-xinerama0
```

## Editor and export behavior

The Windows and Linux shortcuts are listed below. Use Command in place of Control on macOS.

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open one recording |
| Ctrl+Enter | Start transcription |
| Ctrl+F | Search the transcript |
| Ctrl+S | Save UTF-8 plain text |

**Export** also offers SRT, WebVTT and JSON. JSON contains an array of objects with `start_ms`, `end_ms` and `text`. Changes to text preserve cue times. Sonaform writes through Qt's QSaveFile so a failed export does not replace an existing file with a partial write.

## Models and privacy

| Model | Approximate download | Use |
| --- | ---: | --- |
| [Tiny](https://huggingface.co/Systran/faster-whisper-tiny) | 78 MB | Fast drafts and low memory use |
| [Base](https://huggingface.co/Systran/faster-whisper-base) | 148 MB | Default for everyday use |
| [Small](https://huggingface.co/Systran/faster-whisper-small) | 486 MB | Try for harder recordings if you can allow more CPU time and RAM |
| [Turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) | 1.62 GB | Higher-cost multilingual pass. Benchmark it before a long job. |
| [Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3) | 3.09 GB | Full model for offline comparisons on capable hardware. Not locally benchmarked. |

At startup the app estimates the available CPU cores and memory. It uses up to six threads, leaving one logical CPU free when possible. When two or fewer inference threads are available or available memory is below 2.5 GiB, it recommends Tiny and uses 45-second windows. Otherwise it recommends Base and uses 90-second windows. INT8 inference is preferred and FP32 is the fallback. These are estimates, not speed guarantees. You can manually select any model.

Frozen apps read built-in weights from the installation and use a separate per-user directory for additional downloads. The cache is under `%LOCALAPPDATA%/Sonaform/models` on Windows, `~/.local/share/Sonaform/models` on Linux (or XDG_DATA_HOME) and `~/Library/Application Support/Sonaform/models` on macOS. It survives uninstall unless removed separately. Source checkouts use `models/` in the project.

Missing or damaged model files download from Hugging Face on demand. Downloads use pinned revisions and SHA-256 checksums in `sona/models.py`. Ready models can be reused offline. No recording or transcript is uploaded. To preinstall a model while online, run `.venv\Scripts\python.exe -m sona.models small` from the project folder, substituting `tiny` or `base` as needed.

## Packaging targets

The packages in `release/` include Python, Qt, the audio decoder, the transcription engine and two multilingual models. [Choose a download](getting-started.md).

| System | Package and instructions |
| --- | --- |
| Windows 10/11 x64 | Run `Sonaform-1.1.0-windows-x64-setup.exe`. Close the app before upgrades. Setup installs under your user profile and adds a Start menu shortcut. Use Installed apps to uninstall. |
| Ubuntu 22.04 x64 and compatible newer Debian-based desktops | In the build output folder run `sudo apt install ./sonaform_1.1.0_amd64.deb`. APT can fetch missing desktop libraries. Launch Sonaform from the applications menu or with `sonaform`. Remove with `sudo apt remove sonaform`. |
| macOS 14+ Apple silicon or Intel, experimental | Choose the `arm64` DMG for Apple silicon or `x86_64` for Intel. Drag Sonaform to Applications. To uninstall, close the app and move it to the Trash. |

## Checking a download

See the [code signing policy](signing.md) to verify the signature on the checksum list. Maintainers can follow the [publishing guide](publishing.md) to prepare new packages.

Open [SHA256SUMS.txt](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.0/SHA256SUMS.txt). In the download folder, run the command for your system. On Mac, substitute the filename you downloaded.

| System | Command |
| --- | --- |
| Windows PowerShell | `Get-FileHash .\Sonaform-1.1.0-windows-x64-setup.exe` |
| Mac Terminal | `shasum -a 256 Sonaform-1.1.0-macos-arm64.dmg` |
| Ubuntu Terminal | `sha256sum sonaform_1.1.0_amd64.deb` |

The 64 characters must match the line for your file, ignoring capitalization. If they differ, discard the file. A checksum helps detect corruption. It cannot authenticate a publisher. These packages lack a verified publisher signature and macOS notarization.

## Build installers

To produce installation media, use a clean checkout and a separate build environment. On Windows make NSIS 3.13 available on PATH or point MAKENSIS to makensis.exe. Ubuntu needs dpkg-deb and the Qt display libraries listed in `packaging/package.py`. macOS uses ditto and hdiutil.

```sh
python -m pip install -r packaging/build-requirements.txt
python packaging/build.py
```

The build verifies model files, runs source tests in a Git checkout, creates the application with PyInstaller, runs packaged speech checks and creates platform media in `release/`. It replaces previous generated build outputs. Git source archives omit GitHub automation and its checks. Packaged speech checks still run when building from an archive.

Run [Desktop packages](https://github.com/elfilaoussama/sonaform/actions/workflows/desktop.yml) manually. The workflow also installs each package on its own runner and checks transcription from the installed copy. Leave the draft ID blank for a test build.

To prepare a release, create a GitHub draft with tag `vX.Y.Z` matching `sona.runtime.VERSION` and set its target to the full commit SHA on main. Run the workflow on main with that draft's numeric ID. After all four jobs pass, the workflow verifies checksums and attaches the installers and checksum list to the matching draft. Review the files and release notes, tag the tested commit and publish the draft manually.

## Tests and limits

From a Git checkout, run `python -m unittest discover -s .github/checks -v` with both models installed. Tests use a synthetic English recording and build an MP4 with an AAC track in a temporary folder. They cover CPU sizing, model integrity, continuous decoding across a window boundary, GUI controls, cancellation, bad input, speech recognition, edits and exports.

The app handles one file at a time and reads the first audio track. Live dictation and speaker identification are outside this workflow. Auto-detect uses the first speech-bearing window. Mixed mode rechecks each decoding window and can still miss switches within a sentence. Noise and overlapping voices can reduce accuracy. Check important names, figures and subtitle timing against the original. For faint speech, try turning off the silence filter. The editor stores text in memory until export. Cancelling a job retains completed segments.

## License

Sonaform source is available under [MIT](../LICENSE). The license applies to the project's original code. Models, libraries, datasets and other third-party assets retain their own terms. Model weights, recordings from users, installers and local caches are excluded from Git. The short test fixture contains synthesized speech.

## Third-party sources

The installed application's `notices` directory includes component versions and license texts. See also [bundled notices](../packaging/licenses), [runtime versions](../requirements.txt) and [build tools](../packaging/build-requirements.txt). The following upstream sources correspond to the desktop and media libraries in 1.1.0.

- [Qt 6.10.3 source modules](https://download.qt.io/archive/qt/6.10/6.10.3/submodules/) and [Qt for Python 6.10.3](https://github.com/pyside/pyside-setup/tree/v6.10.3)
- [PyAV 16.1.0](https://github.com/PyAV-Org/PyAV/tree/v16.1.0), [FFmpeg 8.0.1](https://github.com/FFmpeg/FFmpeg/tree/n8.0.1) and [PyAV's FFmpeg dependencies, patches and build scripts](https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.0.1-3)
