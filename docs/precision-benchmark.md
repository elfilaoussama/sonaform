# Is a second transcription pass worth the wait?

**Status** · Private CPU pilot. See the [reproduction instructions](../benchmarks/README.md) and [complete results](../benchmarks/precision-summary.csv).

**Decision** · Keep Nano for everyday transcription. Do not introduce Precision on this evidence. A selective Cohere pass saved four edits across 328 words, but three came from two French recordings and Arabic showed no word-level improvement. No individual language cleared the uncertainty and human-review requirements.

## Results

Lower values are better. WER counts word errors per 100 reference words. The pooled column weights each reference word equally. Times cover all 159.48 seconds of audio.

| Configuration | English WER | Arabic WER | French WER | Pooled WER | Edits | Processing | Setup | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nano | 3.60% | 6.38% | 4.07% | 4.57% | 15 | 31.3 s | 5.6 s | 1,084 |
| Full Cohere | 2.70% | 5.32% | 1.63% | 3.05% | 10 | 162.6 s | 8.8 s | 2,453 |
| Nano then selective full Cohere | 2.70% | 6.38% | 1.63% | 3.35% | 11 | 57.8 s | 14.0 s | 2,451 |
| Qwen3-ASR 1.7B | 0.90% | 29.79% | 8.13% | 11.89% | 39 | 198.8 s | 16.4 s | 3,304 |
| Whisper Large-v3 | 3.60% | 11.70% | 8.13% | 7.62% | 25 | 488.5 s | 17.3 s | 3,274 |
| Whisper Turbo | 3.60% | 11.70% | 4.07% | 6.10% | 20 | 579.3 s | 8.1 s | 1,883 |

### Where the second pass helped

| Language | Nano → selective edits | Relative reduction | Paired 95% interval for WER change | Nano → selective RTF |
|---|---:|---:|---:|---:|
| English | 4 → 3 | 25% | −2.29 to 0.00 pp | 0.175 → 0.349 |
| Arabic | 6 → 6 | 0% | 0.00 to 0.00 pp | 0.210 → 0.375 |
| French | 5 → 2 | 60% | −5.77 to 0.00 pp | 0.200 → 0.360 |
| Pooled | 15 → 11 | 26.7% | −2.52 to 0.00 pp | 0.196 → 0.363 |

The zero-width Arabic interval reflects identical edit counts on the six sampled utterances. It gives no assurance of equivalence elsewhere. The router missed one Arabic correction available from a full pass. Across all languages, character error fell from 1.13% to 0.81%, but English character error rose from 0.98% to 1.37%. Full Cohere alone reached 0.75% pooled character error and its pooled WER change interval was −2.92 to −0.31 points.

The selective worker re-decoded six clips, totaling 55.58 seconds. We added its 26.53 seconds of processing to the measured Nano baseline. The workers ran separately, so this sum excludes orchestration latency. The first selective attempt experienced a clock interruption of about 88 minutes on one file. We excluded that entire timing run and repeated all six clips. Both attempts and the matching full-model outputs agreed verbatim. A separate Nano repeat returned identical text in 25.56 seconds. Treat small differences in speed cautiously.

### Alternative reviewers

These exploratory replays reuse the other models’ outputs for the same six clips. Times are sums of recorded clip durations, excluding setup. These rows estimate routing behavior without running a second dedicated worker.

| Reviewer after Nano | English WER | Arabic WER | French WER | Total edits | Estimated processing |
|---|---:|---:|---:|---:|---:|
| Whisper Turbo | 3.60% | 6.38% | 2.44% | 13 | 226.3 s |
| Whisper Large-v3 | 3.60% | 7.45% | 4.07% | 16 | 186.4 s |
| Qwen3-ASR 1.7B | 2.70% | 13.83% | 4.07% | 21 | 102.1 s |

Qwen made just one English word error. Its Arabic output exposed a control prefix on one clip. Removing that prefix in a separate post-hoc check reduced Arabic WER from 29.79% to 25.53%. The primary figures retain the original output. A year spelled out in words also differed from digits in the reference. Such differences illustrate why word errors alone cannot establish semantic accuracy.

## Next validation

Prioritize selective Cohere for French and compare Qwen on English with additional accents. Arabic needs broader speaker and dialect coverage. Use a locked, speaker-disjoint evaluation with at least 30 speakers and 10,000 reference words per language, including real conversations and long recordings. Include blind checks of names, numbers and negation, timed correction trials, repeated device measurements and foreground workload tests. No sub-5% accuracy claim follows from this pilot.

## Study design

We compared the current Nano recognizer against larger candidates using the same recordings. Our proposed Precision mode must cut word error by at least 15% relative to Nano **in each language where we offer it**. A paired 95% interval for the difference must exclude zero in favor of the candidate. We also require evidence that critical mistakes do not increase and people spend less time correcting transcripts. These are product criteria. A small screening run can identify candidates for further study.

### Recordings

We streamed [FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd) development audio, separate from our earlier test-split measurements. We took the first six unique sentence IDs per locale in archive order, restricted to 5–13 seconds and capped at three recordings per gender label when both labels were available. The Arabic development subset has only female labels. We cannot establish speaker independence from these labels.

| Locale | Utterances | Reference words | Female / male labels |
|---|---:|---:|---:|
| English (en_us) | 6 | 111 | 3 / 3 |
| Arabic (ar_eg) | 6 | 94 | 6 / 0 |
| French (fr_fr) | 6 | 123 | 3 / 3 |

Total duration was 159.48 seconds. Each worker read the same mono 16 kHz float waveform, verified by SHA-256 during scoring. We applied Sonaform’s volume policy, which adjusts sustained quiet passages in English and French. There was no voice activity filtering, vocabulary list or inter-clip context. These are short read utterances. Results do not establish performance for meetings, dialects, code-switching, long silences or noisy recordings.

### Desktop configurations

| Candidate | Local variant | Decoding |
|---|---|---|
| [Cohere Transcribe 2 Nano](https://huggingface.co/AugmentedHearing/cohere-transcribe-2.0-nano-onnx/tree/c0ae7fc1dd08f12e7bc4a381a08b271e0e9a7632) | INT8 ONNX | Greedy, language supplied, verbatim with punctuation |
| [Cohere Transcribe 2, 2B](https://huggingface.co/onnx-community/cohere-transcribe-2.0-ONNX/tree/03597dd031704c6ca168d70cfe7026176dd952b5) | Q4 ONNX, Nano waveform frontend | Greedy, same prompt as Nano |
| [Qwen3-ASR 1.7B](https://huggingface.co/thieunv-asilla/sherpa-onnx-qwen3-asr-1.7B-int8/tree/69eb686fd94a4a865bb5340a3d6ac0d7f1fec0d5) | INT8 sherpa-onnx | Greedy, automatic language, 256-token cap |
| [Whisper Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) | CTranslate2 INT8 at runtime | Language supplied, beam 3, temperature 0 |
| [Whisper Turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) | CTranslate2 INT8 at runtime | Same Whisper settings, additional comparator |

Results apply to these configurations. Quantization, preprocessing, the language hint and decoder differ. In particular, Whisper handles a short utterance in a fixed audio window, which can penalize short-file throughput. The timing comparison cannot predict speed on an hour-long recording.

### Selective second pass

Before scoring, we fixed a budget of two utterances per language. Nano’s greedy decoder reported the average negative log probability of its emitted tokens, excluding the end token. We sent the two highest-loss utterances in each language to a second recognizer. Its entire output replaced the corresponding first pass. No reference text was used for selection. This ranks uncertainty within a batch. It does not calibrate a confidence threshold for live speech.

### Measurement and uncertainty

- We sum substitutions, deletions and insertions and divide by total reference words in each language. Character error uses concatenated normalized words. We normalize Unicode with NFKC, case-fold, unify decimal digits, retain internal apostrophes and remove punctuation. Arabic normalization removes tatweel and common vowel marks. Spelling, fused names and acronym spacing can still count as errors.
- We resample paired utterances 10,000 times with replacement, stratified by language for pooled results, using seed 507. We report percentile intervals for candidate WER minus Nano WER in percentage points. Negative values favor the candidate. See [Bisani and Ney on paired ASR evaluation](https://www-i6.informatik.rwth-aachen.de/publications/download/401/Bisani-ICASSP-2004.pdf). Six observations per language make intervals coarse. They do not account for repeated speakers or multiple exploratory comparisons.
- One isolated, below-normal-priority process ran at a time, with three inference threads, one excluded warm-up and a fixed interleaved clip order. Real-time factor (RTF) is processing seconds divided by audio seconds. Lower is faster. Timing includes leveling and decoding. It excludes downloads, model setup, warm-up, file decoding, UI and export. Peak working set covers the entire worker, including initialization. Serial passes use the larger peak. Setup includes imports and the checks performed by each adapter.
- The test PC used Windows 11, Intel Core i7-8650U, 16 GB RAM and Python 3.12.12. Packages included ONNX Runtime 1.32.0, sherpa-onnx 1.13.7, faster-whisper 1.2.1, CTranslate2 4.9.3, NumPy 2.5.5, PyAV 16.1.0, tokenizers 0.23.3 and psutil 7.2.2. Nano and part of the Turbo run overlapped background model downloads. Power and thermal state were uncontrolled. One timed run per configuration supports only directional speed estimates.
