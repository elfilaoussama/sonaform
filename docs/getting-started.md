# Get started with Sonaform

Choose your computer below. The [downloads page](https://elfilaoussama.github.io/sonaform/#downloads) lists the latest version for each platform. Before updating, finish transcription, export your edits and close Sonaform.

**[Windows](#windows)** · **[Mac](#mac)** · **[Ubuntu](#ubuntu)** · **[Make your first transcript](#your-first-transcript)**

> These packages have no verified publisher signature. Windows or macOS may display a warning or block installation. Follow your computer’s security policy. You can [check your download](development.md#checking-a-download) or [run from source](development.md#local-setup).

## Windows

1. On the [downloads page](https://elfilaoussama.github.io/sonaform/#downloads), choose **Windows** for Windows 10 or 11 on a 64-bit Intel or AMD PC.
2. Open the downloaded file and follow the setup instructions.
3. Open **Sonaform** from the Start menu.

## Mac

Mac support is experimental and requires macOS 14 or later. Apple has not notarized these downloads.

1. Choose **Mac** on the [downloads page](https://elfilaoussama.github.io/sonaform/#downloads). If the page asks about an older release, open **Apple menu → About This Mac** and match the chip or processor shown there.
2. Open the installer and follow the steps. For an older disk image, drag **Sonaform** to **Applications** and eject the image.
3. Open **Sonaform** from Applications.

## Ubuntu

On the [downloads page](https://elfilaoussama.github.io/sonaform/#downloads), choose **Ubuntu** for Ubuntu 22.04 on a 64-bit Intel or AMD computer. Open a terminal in the download folder. Replace VERSION in the command below with the number in your downloaded filename. Ubuntu may need an internet connection to install missing system libraries.

```sh
sudo apt install ./sonaform_VERSION_amd64.deb
```

Open **Sonaform** from the applications menu. For updates through Ubuntu’s package manager, you can also [set up the signed APT repository](signing.md#ubuntu-updates-through-apt).

## Your first transcript

1. **Choose a recording.** Drag a file into Sonaform or select **Browse files**. To try it without using your own audio, save [this short sample](https://raw.githubusercontent.com/elfilaoussama/sonaform/main/docs/assets/speech.wav) and open it in Sonaform.
2. **Select Transcribe.** Leave the suggested settings in place. The text appears in sections. If you used the sample, search for **Monday** to find the meeting time.
3. **Save the text.** Select **Export** and choose **Plain text**. Open the saved file to check your work.

For a longer recording, you can cancel and still save the sections that have appeared. [See tips for names, languages, and noisy recordings](help.md).

## Choose a pace

Start with **Balanced**. Sonaform listens for the spoken language and chooses a model that fits your computer. Use **Fast** for a quick draft. If Sonaform offers a download, you can decline and continue with a model already installed.

If you know the language, choosing it can help with short clips and accents. For English, Arabic and French, **Balanced** offers one optional 723 MB download. Choose **Fast** for shorter subtitle sections or to skip the download.

For Moroccan conversations, select **Moroccan Darija (beta)**. **Balanced** can download the smaller Darija model. **Best accuracy** can download the larger model when memory permits. Check names and passages that switch between languages carefully.

**Fast** uses the included Arabic recognition. It also works as a backup when a download is declined or your computer is busy. Use it when you need vocabulary hints or short subtitles. The Darija models time larger sections of speech, up to 25 seconds each.

Sonaform automatically lifts quiet passages in English and French when needed. Your original file stays unchanged.

## Find and check a quote

Type a word into **Filter transcript**. The time beside each match tells you where to listen in the original recording. Hover over it for the exact start and end times. Double-click a line to edit it, then click outside the line to finish. Editing words keeps the timing intact.

Check names, figures and quotes against the recording before publishing. If a soft voice is missing, try transcribing again with **Filter out silence** turned off. Save any edits before restarting. Sonaform doesn’t identify individual speakers.

## Save your work

**Save your work.** Sonaform 1.5.0 saves local drafts for 30 days after the last change. Open **Drafts** to recover text or disable autosave before private work. Export a permanent copy. When a filter is active, **Copy all** and **Export all** include every nonempty line, including hidden lines.

| What you need | What to choose |
| --- | --- |
| Paste the whole transcript into a document | Copy |
| Save a text file for your notes | Plain text (.txt) |
| Add subtitles to a video | SubRip (.srt) or WebVTT (.vtt) |
| Keep start and end times for another app | JSON (.json) |

## Privacy and help

Sonaform processes recordings on your computer. It needs internet access to download additional models or repair damaged ones. It doesn’t upload your recordings, vocabulary hints or transcripts. Choose where to save exports, especially if you use a shared or synced folder.

[Get help](help.md) · [Code signing policy](signing.md) · [Back to Sonaform](../README.md)
