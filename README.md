# Sonaform

[![Source checks](https://github.com/elfilaoussama/sonaform/actions/workflows/tests.yml/badge.svg)](https://github.com/elfilaoussama/sonaform/actions/workflows/tests.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-cc4824)](LICENSE)

Sonaform turns local audio and video into editable transcripts and subtitles. The interface uses Qt 6. Speech recognition uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and PyAV decodes media. An account, GPU, API key and standalone FFmpeg installation are unnecessary.

[User research and roadmap](docs/research.md) · [KPI scorecard](docs/scorecard.md) · [Run the benchmark](benchmarks/README.md) · [Contribute](CONTRIBUTING.md)

![Sonaform desktop interface](preview.png)

## Run from source

Use Python 3.12 in a virtual environment. On Windows you can double-click **Sona.cmd** with uv or Python 3.12 and its py launcher installed. On other systems, or for an explicit setup, run these commands in your activated environment.

```sh
python -m pip install -r requirements.txt
python -m sona.models tiny
python -m sona.models base
python -m sona
```

The current source includes opt-in Turbo and Large-v3, per-recording vocabulary hints and mixed-language detection. The original 1.0.0 installer builds predate these features. Public installers have not yet been released.

## Packaging targets

The local build process produces these files under `release/`. Windows and Linux packages include Python, Qt, the audio decoder, the transcription engine and two multilingual models. The Mac online setup downloads them during installation.

| System | Package and instructions |
| --- | --- |
| Windows 10/11 x64 | Run `Sonaform-1.1.0-windows-x64-setup.exe`. Close the app before upgrades. Setup installs under your user profile and adds a Start menu shortcut. Use Installed apps to uninstall. |
| Ubuntu 22.04 x64 and compatible newer Debian-based desktops | In the build output folder run `sudo apt install ./sonaform_1.1.0_amd64.deb`. APT can fetch missing desktop libraries. Launch Sonaform from the applications menu or with `sonaform`. Remove with `sudo apt remove sonaform`. |
| macOS 14+ Apple silicon or Intel, experimental | Extract `Sonaform-1.1.0-macos-online-setup.zip`, keep the extracted folder together, and open **Install Sonaform.command**. This runs in Terminal, verifies the uv download, installs dependencies and both models, and tests a bundled speech clip. It creates `~/Applications/Sonaform.app`. To uninstall this version, remove that app and `~/Library/Application Support/Sonaform` after closing Sonaform. |

These are unsigned evaluation builds. OS trust policies may prevent them from running. Keep each package with its SHA-256 file. Compare the digest with the release copy using `Get-FileHash` on Windows, `sha256sum` on Linux or `shasum -a 256` on macOS. A checksum detects changes to a download. It does not authenticate a publisher.

The original 1.0.0 Windows x64 and Ubuntu 22.04 x64 packages were tested on the same Intel PC under Windows and WSL. Mac dependency resolution was checked for both architectures. The 1.1.0 build targets and Mac installers still need native validation. No release has been signed, notarized or published. See `packaging/licenses` for third-party notices. Before public distribution, review the licenses and corresponding source requirements of bundled components.

## Transcribe

1. Drop one file into the window or choose **Browse files**. Common formats include WAV, MP3, M4A, Ogg, FLAC, MP4, MOV, MKV and WebM. Codec support depends on the bundled decoder. Videos use the first audio track.
2. Leave **Auto-detect** selected, choose one spoken language for short clips, or try **Mixed languages (beta)** for multilingual recordings. Use **Vocabulary** after selecting a file to suggest names and specialist terms. Hints may cause false insertions. They reset when the file changes.
3. Select **Transcribe**. The words appear as segments with start times. Hover over a time for its precise interval. Cancel stops the worker and keeps any segments already received.
4. Double-click text to edit. Click outside the cell to commit the edit. A blank row is omitted from exports. Search filters the display only.
5. Choose **Copy** or **Export** before closing. Sonaform keeps transcripts in memory and prompts before discarding unsaved work.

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


## Build installers

To produce installation media, use a clean checkout and a separate build environment. On Windows make NSIS 3.13 available on PATH or point MAKENSIS to makensis.exe. Ubuntu needs dpkg-deb and the Qt display libraries listed in `packaging/package.py`. macOS uses ditto and hdiutil.

```sh
python -m pip install -r build-requirements.txt
python packaging/build.py
python packaging/archives.py
```

The build verifies model files, runs source tests, creates the application with PyInstaller, runs packaged offline speech checks and creates platform media in `release/`. It replaces previous generated build outputs. Use `.github/workflows/desktop.yml` manually or with a version tag to run each native build independently. The workflow uploads CI artifacts and does not create a public release. Mac builds produce a separate DMG for each CPU architecture. The online setup is a separate distribution method.

## Tests and limits

Run `python -m unittest discover -v` with both models installed. Tests use a synthetic English recording and build an MP4 with an AAC track in a temporary folder. They cover CPU sizing, model integrity, continuous decoding across a window boundary, GUI controls, cancellation, bad input, speech recognition, edits and exports. Windows developers can use `tests/run.ps1` to regenerate the test speech with an installed English voice.

The app handles one file at a time and reads the first audio track. Live dictation and speaker identification are outside this workflow. Auto-detect uses the first speech-bearing window. Mixed mode rechecks each decoding window and can still miss switches within a sentence. Noise and overlapping voices can reduce accuracy. Check important names, figures and subtitle timing against the original. For faint speech, try turning off the silence filter. The editor stores text in memory until export. Cancelling a job retains completed segments.

## License

Sonaform source is available under [MIT](LICENSE). The license applies to the project's original code. Models, libraries, datasets and other third-party assets retain their own terms. Model weights, recordings from users, installers and local caches are excluded from Git. The short test fixture contains synthesized speech.
