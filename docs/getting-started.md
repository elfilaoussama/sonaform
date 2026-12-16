# Get started with Sonaform

Choose your computer below to download Sonaform 1.1.0. Everything you need for your first transcript is included. Close Sonaform first if you’re updating.

**[Windows](#windows)** · **[Mac](#mac)** · **[Ubuntu](#ubuntu)** · **[Make your first transcript](#your-first-transcript)**

> These packages have no verified publisher signature. Windows or macOS may display a warning or block installation. Follow your computer’s security policy. You can [check your download](development.md#checking-a-download) or [run from source](development.md#local-setup).

## Windows

1. [Download Windows setup](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.0/Sonaform-1.1.0-windows-x64-setup.exe) for Windows 10 or 11 on a 64-bit Intel or AMD PC.
2. Open the downloaded file and follow the setup instructions.
3. Open **Sonaform** from the Start menu.

## Mac

Mac support is experimental and requires macOS 14 or later. Apple has not notarized these downloads.

1. Choose **Apple menu → About This Mac**. If you see **Chip** and an Apple M-series name, [download for Apple silicon](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.0/Sonaform-1.1.0-macos-arm64.dmg). If you see **Processor** and Intel, [download for Intel](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.0/Sonaform-1.1.0-macos-x86_64.dmg).
2. Open the downloaded disk image. Drag **Sonaform** to **Applications**.
3. Eject the disk image and open **Sonaform** from Applications.

## Ubuntu

[Download the Ubuntu package](https://github.com/elfilaoussama/sonaform/releases/download/v1.1.0/sonaform_1.1.0_amd64.deb) for Ubuntu 22.04 on a 64-bit Intel or AMD computer. Open a terminal in the folder where you saved the file and run the following command. Ubuntu may need an internet connection to install missing system libraries.

```sh
sudo apt install ./sonaform_1.1.0_amd64.deb
```

Open **Sonaform** from the applications menu. For updates through Ubuntu’s package manager, you can also [set up the signed APT repository](signing.md#ubuntu-updates-through-apt).

## Your first transcript

1. **Choose a recording.** Drag a file into Sonaform or select **Browse files**. To try it without using your own audio, save [this short sample](https://raw.githubusercontent.com/elfilaoussama/sonaform/v1.1.0/tests/fixtures/speech.wav) and open it in Sonaform.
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

Sonaform processes recordings on your computer. It needs internet access to download additional models or repair damaged ones. It doesn’t upload your recordings, vocabulary hints or transcripts. Choose where to save exports, especially if you use a shared or synced folder.

[Get help](help.md) · [Code signing policy](signing.md) · [Back to Sonaform](../README.md)
