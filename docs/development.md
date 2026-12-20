# Developing Sonaform

For app setup and everyday use, see [Get started](getting-started.md). This guide covers the source tree, runtime behavior and packaging.

[Local checks](#tests-and-limits) · [Contributing](CONTRIBUTING.md) · [Benchmarks](../benchmarks/README.md)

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
| [Base](https://huggingface.co/Systran/faster-whisper-base) | 148 MB | Everyday English and fast multilingual drafts |
| [Small](https://huggingface.co/Systran/faster-whisper-small) | 486 MB | Try for harder recordings if you can allow more CPU time and RAM |
| [Turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) | 1.62 GB | Higher-cost multilingual pass. Benchmark it before a long job. |
| [Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3) | 3.09 GB | Manual option for capable hardware. See the [CPU pilot](precision-benchmark.md). |

Each worker measures available memory and CPU capacity. It uses up to six threads, leaving one logical CPU free when possible. Two or fewer inference threads or less than 2.5 GiB available memory shorten processing windows from 90 to 45 seconds.

Fast prefers Tiny for English and Base otherwise. For English, Arabic and French without vocabulary hints, Balanced first offers [Cohere Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) with 2.25 GiB available. The shared 723 MB [INT8 ONNX export](https://huggingface.co/AugmentedHearing/cohere-transcribe-2.0-nano-onnx) runs on up to three CPU threads with section-level timing. Keep the pinned hashes in `sona/nano.py`, Apache license and NOTICE in sync. Declining or failing a download selects a verified local fallback. A failed inference retries only the unfinished section.

For Whisper, Balanced prefers Base for English and Small otherwise. The desktop reserves Best accuracy for supported Moroccan Darija installations. The worker retains the legacy best mode for compatibility. Base needs 1 GiB available, Small needs 1.75 GiB and three threads, and Turbo needs 3.5 GiB and four threads. A suitable accelerator can satisfy the thread requirement. Manual selection bypasses these estimates.

Auto-detect previews speech with local weights. Below 65% confidence Whisper determines the language. Darija requires explicit selection and uses Arabic decoding as a fallback. The desktop applies bounded local gain to sustained quiet passages in English and French before recognition. The original file and sample count stay intact. Fixed-model command-line benchmarks opt in with `--level`.

The worker considers the recording length, model, available precision, free memory and GPU load. It can use CUDA on compatible PCs and experimental Metal acceleration on supported Apple silicon builds. Very short clips with Tiny or Base stay on the CPU. If accelerated decoding fails, the worker retries the unfinished window on the CPU with the same model and timestamps. No recording leaves the computer. Device selection is a heuristic and performance varies by system.

On eligible Windows and Linux PCs missing cuBLAS, the desktop can offer an optional download from PyPI. It checks for at least 2 GiB free before asking, verifies the pinned wheel against its SHA-256 digest and extracts only the two libraries and their license under the user's Sonaform data folder. Declining keeps transcription available offline. Store-managed installations skip this download.

Frozen apps read built-in weights from the installation and use a separate per-user directory for additional downloads. The cache is under `%LOCALAPPDATA%/Sonaform/models` on Windows, `~/.local/share/Sonaform/models` on Linux (or XDG_DATA_HOME) and `~/Library/Application Support/Sonaform/models` on macOS. It survives uninstall unless removed separately. Source checkouts use `models/` in the project.

Missing or damaged model files download from Hugging Face on demand. Downloads use pinned revisions and SHA-256 checksums in `sona/models.py`. Ready models can be reused offline. No recording or transcript is uploaded. To preinstall a model while online, run `.venv\Scripts\python.exe -m sona.models small` from the project folder, substituting `tiny` or `base` as needed.

## Packaging targets

The packages in `release/` include Python, Qt, the audio decoder, the transcription engine and two multilingual models. [Choose a download](getting-started.md). Substitute the release number for VERSION.

The optional Moroccan Darija path uses the official unmodified fihrIA Q4_K_M and matching BF16 projector, derived from Qwen3-ASR under Apache 2.0. The local llama.cpp CPU runtime is MIT licensed. See `packaging/licenses/` and the packaged notices. Artifact revisions and SHA-256 values are pinned in `sona/darija.py`. Update those pins together with the engine notices. The desktop requests permission before fetching code or weights. It runs the CLI offline, without a network listener. Only one speech window is processed at a time. The runtime is released after each window. F16 key and value caches, a 1,536-token context and a 512-token output limit are intended for short sections. This path has no word alignment or vocabulary hints.

| System | Package and instructions |
| --- | --- |
| Windows 10/11 x64 | Run `Sonaform-VERSION-windows-x64-setup.exe`. Close the app before upgrades. Setup installs under your user profile and adds a Start menu shortcut. Use Installed apps to uninstall. |
| Ubuntu 22.04 x64 and compatible newer Debian-based desktops | In the build output folder run `sudo apt install ./sonaform_VERSION_amd64.deb`. APT can fetch missing desktop libraries. Launch Sonaform from the applications menu or with `sonaform`. Remove with `sudo apt remove sonaform`. |
| macOS 14+ Apple silicon or Intel, experimental | Open `Sonaform-VERSION-macos.pkg`. The installer selects the native app. For older disk images, drag Sonaform to Applications. To uninstall, close the app and move it to the Trash. |

## Checking a download

See the [code signing policy](signing.md) to verify the signature on the checksum list. Maintainers can follow the [publishing guide](publishing.md) to prepare new packages.

Open [SHA256SUMS.txt](https://github.com/elfilaoussama/sonaform/releases/latest/download/SHA256SUMS.txt). In the download folder, run the command for your system. Replace VERSION with the release number and use the filename you downloaded.

| System | Command |
| --- | --- |
| Windows PowerShell | `Get-FileHash .\Sonaform-VERSION-windows-x64-setup.exe` |
| Mac Terminal | `shasum -a 256 Sonaform-VERSION-macos.pkg` |
| Ubuntu Terminal | `sha256sum sonaform_VERSION_amd64.deb` |

The 64 characters must match the line for your file, ignoring capitalization. If they differ, discard the file. A checksum helps detect corruption. It cannot authenticate a publisher. These packages lack a verified publisher signature and macOS notarization.

## Build installers

To produce installation media, use a clean checkout and a separate build environment. For Windows and macOS, install the Velopack CLI with `dotnet tool install -g vpk --version 1.2.161`. Use a local .NET 10 SDK. Ubuntu needs dpkg-deb and the Qt display libraries listed in `packaging/package.py`. macOS uses ditto, lipo, pkgbuild, productbuild and Installer. Follow the [Mac assembly steps](publishing.md#one-mac-installer) for the final package.

```sh
python -m pip install -r packaging/build-requirements.txt
python packaging/build.py
```

The build verifies model files, runs source tests in a Git checkout, creates the application with PyInstaller, runs packaged speech checks and creates platform media in `release/`. It replaces previous generated build outputs. Git source archives omit development checks. Packaged speech checks still run when building from an archive.

Use the appropriate local machine for each platform. Install the result and verify a transcript before sharing the package.

Change `VERSION` in `sona/runtime.py` and the version heading in `.github/release-notes.md` together. Run builds locally from the same reviewed commit on each target system. Follow [the release checklist](publishing.md#release-approval) before publishing.

## Tests and limits

From a Git checkout, run `python -m unittest discover -s .github/checks -v` with both models installed. Tests use a synthetic English recording and build an MP4 with an AAC track in a temporary folder. They cover CPU sizing, model integrity, continuous decoding across a window boundary, GUI controls, cancellation, bad input, speech recognition, edits and exports.

The app handles one file at a time and reads the first audio track. Live dictation and speaker identification are outside this workflow. Auto-detect uses the first speech-bearing window. Mixed mode rechecks each decoding window and can still miss switches within a sentence. Noise and overlapping voices can reduce accuracy. Check important names, figures and subtitle timing against the original. For faint speech, try turning off the silence filter. The editor stores text in memory until export. Cancelling a job retains completed segments.

## License

Sonaform source is available under [MIT](../LICENSE). The license applies to the project's original code. Models, libraries, datasets and other third-party assets retain their own terms. Model weights, recordings from users, installers and local caches are excluded from Git. The short test fixture contains synthesized speech.

## Third-party sources

The installed application's `notices` directory includes component versions and license texts. See also [bundled notices](../packaging/licenses), [runtime versions](../requirements.txt) and [build tools](../packaging/build-requirements.txt). The following upstream sources correspond to the desktop and media libraries in 1.3.0.

- [Qt 6.10.3 source modules](https://download.qt.io/archive/qt/6.10/6.10.3/submodules/) and [Qt for Python 6.10.3](https://github.com/pyside/pyside-setup/tree/v6.10.3)
- [PyAV 16.1.0](https://github.com/PyAV-Org/PyAV/tree/v16.1.0), [FFmpeg 8.0.1](https://github.com/FFmpeg/FFmpeg/tree/n8.0.1) and [PyAV's FFmpeg dependencies, patches and build scripts](https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.0.1-3)
