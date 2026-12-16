# Get started with Sonaform

Choose your computer below. There’s no public installer yet, so the instructions walk you through opening Sonaform from the project files. You’ll need an internet connection for setup. After that, you can transcribe offline.

**[Windows](#windows)** · **[Linux or Mac](#linux-and-macos)** · **[Already set up? Make your first transcript](#your-first-transcript)**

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

1. **Choose a recording.** Drag a file into Sonaform or select **Browse files**. To try it without using your own audio, open `speech.wav` in the project’s `tests/fixtures` folder.
2. **Select Transcribe.** Leave the suggested settings in place. The text appears in sections. If you used the sample, search for **Monday** to find the meeting time.
3. **Save the text.** Select **Export** and choose **Plain text**. Open the saved file to check your work.

For a longer recording, you can cancel and still save the sections that have appeared. [See tips for names, languages, and noisy recordings](help.md).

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

[Get help](help.md) · [Back to Sonaform](../README.md)
