# Help with Sonaform

[Set up the app](getting-started.md) · [Make your first transcript](getting-started.md#your-first-transcript) · [Save your work](getting-started.md#save-your-work)

## Where can I find help?

On Windows and Ubuntu since 1.2.0, open **Help → Getting started** or press **F1** for a quick guide. Choose **Keyboard shortcuts** to see the keys for opening, transcribing and saving a recording. **About Sonaform** shows your installed version.

## How do I get updates?

Choose **Help → Check for updates** to check now. Open **Updates** beside Help and turn on **Check for updates automatically** for daily checks. **What’s new** shows release notes. Stable is the default. Choose Beta only if you want to try early releases. Switching back to Stable waits for a newer stable version.

Choose **Download update** and keep working. You can pause and resume the download. On Windows, export your edits and choose **Restart and update**. If you prefer, turn on **Download updates automatically** and **Install when I quit**. Installation waits until the download is verified and you quit with no active transcription or unsaved changes. On Ubuntu, finish in the system installer or use APT. Microsoft Store and Flatpak handle their own updates.

**Using a Mac?** The latest Mac version is 1.1.1. Check the [Mac downloads](https://elfilaoussama.github.io/sonaform/#downloads) for new versions.

**Using 1.1.1 or earlier on Windows or Ubuntu?** Export your work and close the app. Install the [latest version for your computer](https://elfilaoussama.github.io/sonaform/#downloads) once to get these controls. The new Windows app uses a separate installation folder. If you have two shortcuts, check the installed version under **Updates**. Keep your downloaded models in place.

## Can I use it without the internet?

Yes. Tiny and Base come with the app. If an automatic mode offers a download, choose **No** to keep working with an installed model. For a specific model, pick a manual option marked **Ready offline**. Additional models and repairs need an internet connection. Your recordings and transcripts stay on your computer unless you choose to share them.

## Can I use one download for English, Arabic and French?

Yes. Choose **Balanced** and select your recording’s language. If there is enough available memory and disk space, you can add Cohere Nano once (723 MB). You can decline and keep working offline. If a download stops, the next attempt reuses verified files.

Nano groups speech into sections of up to 30 seconds. Choose **Fast** for shorter subtitles. Adding vocabulary hints or choosing **Mixed languages** uses a different model. Auto-detect can offer Nano when it recognizes one of the three languages with enough confidence.

## How do I get Moroccan Darija?

Choose **Moroccan Darija (beta)**, then **Balanced** or **Best accuracy**. When you transcribe, Sonaform offers a one-time download if your computer has enough available memory and disk space. Allow up to 749 MB for Balanced or 1,670 MB for Best accuracy, including the shared speech engine. Downloads come directly from the model and engine publishers. Once installed, recognition works offline.

Choose **Fast** to use the included Arabic model, or if you need vocabulary hints and shorter subtitles. The specialized models time speech in sections of up to 25 seconds. A short temporary audio file on your computer is removed after each section. Check names, numbers and language switches against your recording.

The add-on targets direct installations on x64 Windows and Ubuntu and Apple silicon Macs. Native Mac testing is pending. Other builds, including Microsoft Store and Flatpak, use the built-in Arabic recognition. If memory runs low, Sonaform can finish with Arabic recognition and mark the transcript accordingly. Find the model and engine credits under **Help → About Sonaform → Third-party licenses**.

## What can I open?

Open one recording at a time. Common formats include MP3, WAV, M4A, FLAC, MP4, MOV, MKV, and WebM. A video must contain audio. If there are several audio tracks, Sonaform transcribes the first. It doesn’t label individual speakers.

## How do I get a better transcript?

- **A name keeps coming out wrong.** After choosing a file, open **Vocabulary** and type the correct spellings, separated by commas. Check the result before saving. Hints can introduce mistakes and reset when you change recordings.
- **The language is wrong.** Choose the spoken language yourself, especially for short clips. Try **Mixed languages (beta)** if the speaker changes languages. A brief switch within one sentence can be missed.
- **A quiet voice is missing.** Save your edits, turn off **Filter out silence**, and try again. Listen to the original to check for words added during pauses.
- **The job is taking too long.** Try **Fast** for a draft or **Balanced** for everyday work. For Moroccan Darija, **Best accuracy** can take longer than playing the recording.

## How do I find a quote or fix a mistake?

Search for a word you remember. If the results look incomplete, clear the search box. Use the time beside a line to locate the passage in your audio or video player. Double-click the text to edit it, then click outside the line. The time stays the same.

## Why did my export include more than the search results?

Search changes what’s visible. **Copy** and **Export** include the entire transcript, excluding blank lines. To save just one quote, double-click the line and select the words you want to copy.

## Is my work saved automatically?

Yes. From 1.5.0, **Drafts** saves text, timing, language and the source file path locally by default. It does not copy your recording. Drafts are readable by your computer account and may be included in device backups. They expire after 30 days without changes, checked on launch and when opening Drafts. Export a permanent copy of important work.

For private work, turn off autosave in **Drafts** before starting. This preference persists. Delete earlier drafts separately. In private mode, export before leaving the transcript. If you cancel a job, you can still export completed lines.

Open **Drafts** and select **Storage** to review optional files and abandoned downloads. Finish active jobs before removing anything. You can download optional models again when needed.

## Still stuck?

[Report a problem](https://github.com/elfilaoussama/sonaform/issues/new?template=quality.md) or [suggest an improvement](https://github.com/elfilaoussama/sonaform/issues/new?template=idea.md). GitHub issues are public. Please keep recordings, transcripts, names, and file paths out of the report.

[Back to Sonaform](../README.md)
