# Does a second pass improve everyday transcription?

**Validation study · 33,011 words** · [Benchmark overview](README.md)

Nano plus selective Cohere 2B reduced word error from 8.56% to 7.08% across 33,011 reference words. That saved 489 edits, or 17.31% relative. It also more than doubled processing time and introduced a confirmed negation error relative to the human reference. Keep Nano as the everyday option. Preserve the original transcript when developing a future review workflow.

[Aggregate results](validation.csv) · [Study protocol](validation-protocol.md) · [Reproduction instructions](reproduce-validation.md)

## Results by language

| Language | Reference words | Common Voice contributor IDs | Nano errors | With review | Nano WER | Review WER | Relative reduction |
|---|---:|---:|---:|---:|---:|---:|---:|
| English | 11,002 | 877 | 807 | 675 | 7.34% | 6.14% | 16.36% |
| Arabic | 11,009 | 488 | 1,115 | 956 | 10.13% | 8.68% | 14.26% |
| French | 11,000 | 731 | 903 | 705 | 8.21% | 6.41% | 21.93% |
| Pooled | 33,011 | — | 2,825 | 2,336 | 8.56% | 7.08% | 17.31% |

Each language exceeds the 10,000-word and 30-speaker targets on Common Voice alone, using distinct contributor IDs as the available proxy for people. No biometric verification was performed. The added conversation samples are excluded from those speaker counts. No language reached 5% WER overall.

## Results by condition

Each entry shows baseline → reviewed word error. The noise subset uses different utterances from the original read subset. Compare systems within a column. Differences between columns cannot isolate the effect of noise alone.

| Language | Original read | Read with recorded noise | Conversational speech | With self-reported accent label¹ |
|---|---:|---:|---:|---:|
| English | 6.94 → 5.86% | 8.19 → 6.37% | 8.79 → 7.89% | 5.46 → 4.72% |
| Arabic | 6.95 → 5.91% | 7.50 → 5.91% | 40.62 → 36.25% | 8.12 → 7.00% |
| French | 6.99 → 5.35% | 7.38 → 5.27% | 19.60 → 17.20% | 6.21 → 4.53% |

¹ Overlapping Common Voice subset. English had 531 labeled clips (5,530 words), Arabic 45 (357 words), French 448 (4,640 words). Labels include English from South Asia, North America and England, Arabic labels including Egyptian, Levantine and North African, and French from France, Belgium, Canada, Morocco and Senegal. These are optional, inconsistent free-text labels. The figures cannot support rankings by accent or coverage claims for all speakers. The Arabic conversation subset covers Egyptian speech. Darija is outside this study.

## Statistical uncertainty

Paired 95% percentile intervals for the change in WER on Common Voice, in percentage points, from 10,000 resamples of contributor IDs with replacement (seed 507). All clips from a sampled ID travel together. Each bootstrap replicate recomputes the ratio of total edits to total words. Negative values favor review.

| Language | Read words including mixed-noise clips | Relative reduction | 95% interval for change |
|---|---:|---:|---:|
| English | 10,001 | 17.11% | −1.81 to −0.78 pp |
| Arabic | 10,002 | 16.29% | −1.46 to −0.84 pp |
| French | 10,000 | 23.52% | −2.27 to −1.25 pp |

Intervals are pointwise and conditional on the observed routing. They exclude the conversation subsets, which have few independent sessions or lack reliable speaker labels. No population-wide inference follows from them. This study uses a separate corpus from the FLEURS pilot. Training-set overlap and speaker overlap across sources cannot be ruled out.

## Cost and failure analysis

| Metric | Nano | Nano plus selective review |
|---|---:|---:|
| Total inference on 5 h 31 min 34 s of audio | 77.1 min | 182.0 min |
| Compute minutes per audio hour | 14.0 | 32.9 |
| Real-time factor | 0.233 | 0.549 |
| Peak worker working set | 1,082 MiB | 2,465 MiB |
| Empty final transcripts | 2 | 2 |

Review covered 1,136 of 3,411 clips, totaling 6,500 seconds. Compared with Nano it reduced the edit count on 378 clips, increased it on 90 and left it unchanged on the rest. All 3,411 clips were scored. Empty outputs incurred full deletion costs. Production fallback to Whisper was disabled to measure each method directly.

The reviewer changed an affirmative statement to a negative one on an English meeting clip. The reference and Nano agreed on “was complicated enough”. The review produced “wasn’t complicated enough”. This is a critical regression against the reference. An exploratory token check flagged three new English and two new Arabic negation mismatches. One other English flag was a colloquial contraction with equivalent meaning. The automatic check is a triage aid. It cannot certify name, number or negation safety. No timed human correction trial was performed.

## Data and method

- [Common Voice 22](https://huggingface.co/datasets/fsicoli/common_voice_22_0/tree/ae911de250fe9375d08e2daa2105b671d659d446) test splits. Seed 507, unique normalized text and decoded audio per language, at least two positive votes and six normalized words, up to ten recordings per contributor. Alternate random draws with round-robin draws from nonempty accent labels while available. This deliberately changes the natural accent mix.
- [DEMAND](https://huggingface.co/datasets/philgzl/demand/tree/29f46e613920cc05db198fd4ad7992e874e7f60f) recorded kitchen, living room, washing, field and park ambience. Every fifth read utterance was mixed at 10 dB whole-waveform RMS SNR before volume leveling. The mixed samples simulate background noise. The original recordings may already contain incidental noise.
- [AMI](https://huggingface.co/datasets/edinburghcstr/ami/tree/46f28f2503e2ec48f8867a84eef356c70476beab) English headset meeting turns (80 clips, 1,001 words), [Casablanca](https://huggingface.co/datasets/UBC-NLP/Casablanca/tree/8951b1b88e28c1107142ced57967b8d16350951d) Egyptian Arabic conversational segments (82 clips, 1,007 words) and [SUMM-RE](https://huggingface.co/datasets/linagora/SUMM-RE/tree/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0) French meeting turns (36 clips, 1,000 words). First test shard per source, random order with seed 508. English and Arabic required at least five words. French used annotated 3–24 second turns. These are excerpts of human dialogue. Overlap handling, speaker diarization and continuous meeting transcription were not tested.
- Only the strongest pilot reviewer was promoted to this validation. We used the same [Nano INT8 export](https://huggingface.co/AugmentedHearing/cohere-transcribe-2.0-nano-onnx/tree/c0ae7fc1dd08f12e7bc4a381a08b271e0e9a7632) and [full Cohere Q4 export](https://huggingface.co/onnx-community/cohere-transcribe-2.0-ONNX/tree/03597dd031704c6ca168d70cfe7026176dd952b5) with the common waveform frontend, supplied language, greedy verbatim decoding and Sonaform leveling. No test-time tuning. Review replaced the highest-loss third of clips per language, rounded down, by average negative log probability of emitted Nano tokens excluding EOS. Selection uses no references. This is a corpus-level ranking. A single recording would require a separately validated selection rule.
- WER sums word substitutions, deletions and insertions divided by reference words. CER applies edit distance to concatenated normalized words. Text uses Unicode NFKC, case folding, decimal normalization, punctuation filtering, internal apostrophes and removal of Arabic vowel marks and tatweel. Spellings, number conventions, disfluencies and dialect orthography can affect scores.
- Windows 11, Intel Core i7-8650U, 16 GB RAM, Python 3.12.12, ONNX Runtime 1.32.0, three inference threads, one below-normal-priority worker at a time. Single timed pass including leveling and inference. Excludes preparation, file I/O, warmup, export and model setup (Nano 7.18 and 10.50 seconds across two launches, reviewer 8.85 seconds). Peak is the larger serial process peak. Some baseline work overlapped data preparation. Timings are local observations without controlled thermal conditions. No remote inference, telemetry submission or hosted runners.
- Only aggregate measurements are included here. Casablanca is marked CC BY-NC-ND 4.0. Refer to each dataset’s terms before reuse. Audio, individual predictions, contributor IDs and reference texts are excluded.

## Decision and next test

The 15% relative threshold passed in English and French, missed in Arabic, and all three read-subset intervals favored review. The critical regression and missing human correction-time evidence block automatic replacement. Test a user-controlled comparison that preserves the original and highlights changed negations, numbers and names. Re-evaluate on unseen meetings and time the corrections with native reviewers. Keep this validation set frozen for regression checks.
