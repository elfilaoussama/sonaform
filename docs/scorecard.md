# Sonaform acceptance scorecard

**Primary outcome** — median minutes of active human correction per hour of audio, with an independent quality check. A model only saves work if the final transcript is acceptable. A faster draft that omits a deadline fails that test.

## Pilot measurements

The [reproducible comparison](../benchmarks/README.md) uses the same 303 reference words twice. One condition is clean read English and the other adds 10 dB white noise. Each file is 133.47 seconds. The test machine ran Windows x64 on an Intel i7-8650U with 16 GiB RAM, four CPU inference threads, INT8, VAD, word timestamps and English selected. Hardware detection suggested Tiny under the available-memory conditions. The test explicitly requested each model.

| Configuration | Clean WER (edits) | Noisy WER (edits) | Clean / noisy time | Clean / noisy RTF | Peak worker MiB, clean / noisy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny | 13.20% (40) | 26.07% (79) | 24.14 / 9.45 s | 0.181 / 0.071 | 295 / 288 |
| Base | 10.23% (31) | 19.80% (60) | 24.88 / 18.36 s | 0.186 / 0.138 | 344 / 348 |
| Small | 8.25% (25) | 13.20% (40) | 77.29 / 60.28 s | 0.579 / 0.452 | 718 / 684 |
| Turbo | 5.61% (17) | 6.93% (21) | 192.47 / 274.51 s | 1.442 / 2.057 | 1849 / 1888 |
| Large-v3 | Untested | Untested | — | — | — |

WER counts edits divided by reference words. RTF divides processing time by recording duration. Lower is better for both. Timings include process startup and model checks. A single run per file can fluctuate with cache warmth, system load, worker monitoring and automatic window sizing. Do not infer that adding noise speeds up inference. A single narrator and noise augmentation cannot represent all users. Ordered, bounded cues passed the structural check in completed runs. No acoustic alignment was scored.

**Interpretation.** Small removed 20 edits relative to Base on the noisy sample, a one-third reduction, for 41.92 seconds of extra wait. On clean speech Turbo saved eight more edits than Small at an additional 115.18 seconds. If a person must wait for the entire job, those eight edits would have to save about 14.4 seconds each just to break even. This is a decision rule to investigate, not a measured human saving. Turbo eliminated 19 of Small's 40 noisy edits, at a cost of 214.23 extra seconds. Try Base for quick notes, Small as the daily accuracy option and Turbo for difficult review when elapsed time is secondary.

[Clean results](../benchmarks/results/clean.jsonl) · [Noise results](../benchmarks/results/noise.jsonl). These are exploratory thresholds set during the pilot. The next validation should fix the thresholds before testing on held-out speakers.

## Proposed acceptance criteria

These are engineering targets chosen for a pilot. They are not existing product claims or industry standards. A passing result on one sample cannot clear a population-level gate.

| Goal | Definition and provisional target | Current evidence |
| --- | --- | --- |
| Less correction work | Median active review time ≤15 min per audio hour **and** ≥25% lower than Base plus manual review. Count only exports that pass an independent review. Also report time from import through acceptance, including waiting. | No user pilot yet |
| Trustworthy final output | Residual WER ≤2% and zero uncorrected critical errors in accepted pilot exports. Critical means a changed identity, action, amount, date, negation or speaker attribution that changes meaning. | Unmeasured |
| Daily drafts | Corpus WER ≤10% clean and ≤15% noisy within each tested language, median RTF ≤0.60 on the reference laptop, p95 peak worker RSS ≤1.5 GiB. | Small met the point thresholds on these clips. No percentile or general claim. |
| Heavy review | ≥15% relative WER reduction vs Small on difficult speech and ≤2.0 median RTF on the reference machine. No increase in critical error count. | Turbo improved noisy WER by 47.5% relatively. That run exceeded the speed target at 2.057 RTF. Critical errors and representative difficult material still need review. |
| Names and numbers | Label exact entity spans. Recall ≥95%, precision ≥98%, invented hinted terms ≤1 per 100 absent distractors. Compare identical audio with and without hints. | Feature exists, benefit unmeasured |
| Safe review shortcuts | Flag ≥90% of critical errors while asking users to review ≤25% of recording duration. Compare false negatives using full human review. | Proposed |
| Missing or invented text | False words per minute of manually labeled non-speech ≤0.1. Zero fabricated sentences on a 30-minute non-speech set. Uncovered reference speech ≤1% of duration using a 500 ms boundary tolerance. | Digital silence unit test only |
| Languages and dialects | Compare each cohort against its own Base baseline. No cohort WER regression >2 percentage points. Preserve the spoken language in ≥95% of annotated switches, including the original script where requested. | Mixed mode wiring tested separately. No bilingual accuracy result. |
| Speaker labels | Diarization error rate ≤15% for 2–4 speakers, 250 ms boundary collar and overlap included. Report missed speech, false alarms, speaker confusion and speaker-attributed WER separately. | No diarization yet |
| Subtitle quality | 100% parseable SRT and VTT, zero overlapping or out-of-range cues for single-speaker mode, p95 absolute start and end error ≤500 ms against human boundaries. | Structural checks only |
| Reliability | At least 99 of 100 queued files finish or return an actionable input error. After 20 forced interruptions, zero lost reviewed edits, no duplicate cues and ≤90 s of work repeated per job. | Cancellation and bad-file tests exist. Recovery and queue unbuilt. |
| Privacy and installation | Zero outbound requests with models installed during controlled network capture. At least 9 of 10 new users per OS export their first transcript unaided within five minutes after setup. | Local execution by design. Network audit and onboarding study outstanding. |

## How to decide

1. Freeze model hashes, decoder settings, the scorer and the test split. Start with 10 hours of permitted or consented material from at least 40 speakers. Include quiet notes, distant classes, calls, overlap, names, accents, switches, silence and music. Sample at least two hours per priority language group and track any overlap between groups.
2. Score the same clips on each candidate. Counterbalance model order and run each three times after one warmup. Separate cold start from steady-state speed. Log OS, CPU, threads, compute type, available RAM, peak worker memory and failures. Publish the number of failed jobs instead of dropping them from the denominator.
3. Report pooled WER as total edits divided by total reference words. Also report each language, scenario, speaker group and worst group. Estimate paired 95% intervals by resampling speakers. Use human-approved transcription conventions for multilingual speech and separate character-error scoring where words cannot be split reliably.
4. Run the [proposed user study](research.md#discovery-plan). Track idle time separately and request explicit consent for any measurements. Export only aggregates. Never require telemetry, personal audio or transcripts in issues.
5. Promote a new default only if human review time improves, quality gates hold and uncertainty excludes a meaningful regression. Keep the previous default if a key cohort is underpowered. Treat silent data loss or an unapproved audio upload as a release blocker.
