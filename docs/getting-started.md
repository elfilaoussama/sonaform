# Get started with Sonaform

Sonaform is free to use. For now, you’ll need to run it from the project files. There’s no public installer yet. The first setup needs an internet connection. After that, you can transcribe offline with the models you’ve installed.

## Windows

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if you don’t already have it. If you have Python 3.12 with the Windows Python launcher, you can skip this step.
2. [Download the Sonaform source ZIP](https://github.com/elfilaoussama/sonaform/archive/refs/heads/main.zip) and extract it to a folder you can keep.
3. Open the extracted folder and double-click **Sona.cmd**. The first launch sets up the app and downloads two transcription models. Leave the window open until Sonaform starts.

Use **Sona.cmd** to open the app again. If setup stopped early, run **setup.cmd** in the same folder to retry and see any error message.

## Linux and macOS

These steps need a desktop environment and a terminal. We’ve tested the app on Ubuntu 22.04. Mac support is experimental.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. [Download the source ZIP](https://github.com/elfilaoussama/sonaform/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing `requirements.txt`.
3. Run these commands in order.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python -m sona.models tiny
.venv/bin/python -m sona.models base
.venv/bin/python -m sona
```

Next time, run only the last command from that folder. On Ubuntu, if the window fails to open with an error about the xcb plugin, check the [desktop dependencies](development.md#linux-desktop-libraries).

## Your first transcript

1. **Add a recording.** Drag one file into the window or choose **Browse files**. Common formats include MP3, WAV, M4A, FLAC, MP4, MOV, MKV and WebM. If a video contains several audio tracks, Sonaform uses the first.
2. **Choose the language.** Leave **Auto-detect** on, or choose the language yourself for short or noisy clips. Try **Mixed languages (beta)** if the language changes during the recording. It can miss a quick switch in the middle of a sentence.
3. **Choose a model.** Start with the recommendation. Tiny works well for a quick draft on a less powerful computer. Base is a good starting point for everyday recordings. Try Small if you have more time to wait. The app shows whether your selection is ready offline or needs a download.
4. **Add difficult words if needed.** Select **Vocabulary** and enter names or specialist terms, separated by commas. These are hints, so check the spelling in the transcript. Selecting a new file clears them.
5. **Select Transcribe.** Text appears in sections as the recording is processed. If you cancel, you can still save the sections that have appeared.

## Find and check a quote

Type a word into **Find in transcript**. The time beside each match tells you where to listen in the original recording. Hover over it for the exact start and end times. Double-click a line to edit it, then click outside the line to finish. Editing words keeps the timing intact.

Check names, figures and quotes against the recording before publishing. If a soft voice is missing, try transcribing again with **Filter out silence** turned off. Save any edits before restarting. Sonaform doesn’t identify individual speakers.

## Save your work

**Export before closing.** Sonaform keeps the transcript in memory. **Copy** and **Export** include every nonempty line, even when search hides some lines.

| What you need | What to choose |
| --- | --- |
| Paste the whole transcript into a document | Copy |
| Save a text file for your notes | Plain text (.txt) |
| Add subtitles to a video | SubRip (.srt) or WebVTT (.vtt) |
| Keep start and end times for another app | JSON (.json) |

## Privacy and help

Sonaform processes recordings on your computer. It connects to the internet during setup and when it needs to download or repair a model. It doesn’t upload your recordings, vocabulary hints or transcripts. Choose where to save exports, especially if you use a shared or synced folder.

[Report a problem](https://github.com/elfilaoussama/sonaform/issues/new/choose) without including private recordings or personal details. [Back to Sonaform](../README.md)
