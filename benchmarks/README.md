# Sonaform benchmarks

**Start with Balanced for everyday transcription.** Fast works from the first launch. For Moroccan Darija, the optional larger model made fewer mistakes in a small test and took about three times as long.

[Full measurements (CSV)](results.csv) · [Methods](#how-to-read-the-results) · [Run the comparisons](#study-index)

## English, Arabic and French

We tested 3,411 clips containing **33,011 words**. The study included read speech, recorded background noise mixed into a subset, and excerpts of human conversations. We measured the optional Nano model used in Balanced with the language selected. Results for automatic detection and fallback models may differ.

| Language | Reference words | Nano WER | Experimental review WER | Nano time per audio hour | Review time per audio hour |
|---|---:|---:|---:|---:|---:|
| English | 11,002 | 7.34% | 6.14% | 13.5 min | 30.0 min |
| Arabic | 11,009 | 10.13% | 8.68% | 14.6 min | 34.5 min |
| French | 11,000 | 8.21% | 6.41% | 13.6 min | 34.1 min |
| **Combined** | **33,011** | **8.56%** | **7.08%** | **14.0 min** | **32.9 min** |

**Why the second pass stays experimental.** Reviewing the least confident third of each language with a larger model saved 489 word edits. It also increased errors on 90 clips, reversed the meaning of one English sentence and raised peak worker memory from 1,082 to 2,465 MiB. Sonaform 1.3.0 leaves that automatic replacement out.

### Where recordings get difficult

| Nano on the validation set | English WER | Arabic WER | French WER |
|---|---:|---:|---:|
| Read speech as recorded | 6.94% | 6.95% | 6.99% |
| Read speech with added environmental noise | 8.19% | 7.50% | 7.38% |
| Conversation excerpts | 8.79% | 40.62% | 19.60% |

Conversation coverage was limited to English and French meeting excerpts and Egyptian Arabic speech. In particular, the Arabic result depends strongly on the type of recording. [Read the study, uncertainty estimates and limitations](validation.md).

## Moroccan Darija · beta

We compared six code-switching clips from [DarijaCS-Prism](https://huggingface.co/datasets/Morocco-MITNRA-Labs/DarijaCS-asr-eval), totaling 151 words and 72.84 seconds. The two rows below use the integrated worker with adaptive CPU settings.

| Mode | Model | Edits | WER | Processing time | Peak memory |
|---|---|---:|---:|---:|---:|
| Balanced | [fihrIA 0.6B](https://huggingface.co/fihriaLab/fihrIA-ASR-0.6B-GGUF) | 36 | 23.84% | 48.94 s | 1,379 MiB |
| Best accuracy | [fihrIA 1.7B](https://huggingface.co/fihriaLab/fihrIA-ASR-1.7B-GGUF) | 26 | 17.22% | 168.13 s | 2,701 MiB |

The larger model saved ten edits and added about two minutes. These short clips do not represent all Moroccan speakers or spelling conventions. Check names and passages that switch languages. The separate Arabic study above cannot predict Darija accuracy.

## Study index

| Study | Question | Scope | Evidence |
|---|---|---|---|
| Validation | Does automatic review help? | 33,011 words, three languages | [Report](validation.md) · [Protocol](validation-protocol.md) · [Run](reproduce-validation.md) |
| Model pilot | Which larger reviewers merit testing? | 328 FLEURS words, three languages | [Report](../docs/precision-benchmark.md) · [Run](reproduce-pilot.md) |
| Compact models | Which lightweight models warranted further testing? | 55 read clips plus a separate eight-clip dialect screen | [Historical results](historical.csv) |
| Darija | Is a larger download worthwhile? | Six multilingual Moroccan clips | [Historical results](historical.csv) |
| Whisper baseline | How does added white noise affect transcription? | The same 303 English words in two conditions | [Run](../.github/checks/benchmarks/README.md) |

## How to read the results

- **Word error rate (WER)** counts replacements, missed words and extra words per 100 reference words. Lower is better. Combined WER uses total edits divided by total words. Character error rate (CER) applies the same calculation to characters.
- **Real-time factor (RTF)** divides processing seconds by audio seconds. An RTF of 0.25 corresponds to about 15 processing minutes per hour of audio. **Peak MiB** is the recorded process or worker peak for that test configuration. It can be shared across several rows.
- **Timing scope** in the [common CSV](results.csv) distinguishes inference, whole-worker measurements and exploratory replays from cached outputs. Blank fields indicate unmeasured values. The validation used three CPU threads on a Windows laptop with an Intel Core i7-8650U and 16 GB of RAM. Device load and thermal conditions affect speed.
- Compare configurations within the same study, language and condition. Rows labeled **all**, **cv** (Common Voice), **labeled** (self-reported accent) and individual noise scenes overlap. Do not sum them. The compact and Darija screens used different samples.
- The historical rows preserve earlier measurements. Only aggregate data is included. From the repository root, run `python benchmarks/report.py` to regenerate the common CSV from the three checked-in source tables.
