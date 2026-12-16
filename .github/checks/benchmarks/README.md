# Run a local comparison

The benchmark calls the same isolated worker as the editor. It prints aggregate metrics, never the transcript. Models need to be installed before timing. Run from the repository root inside the project environment. Set `PYTHONPATH` to `.github/checks` for this session with `export PYTHONPATH=.github/checks` in Bash or `$env:PYTHONPATH = '.github/checks'` in PowerShell.

```sh
python -m pip install duckdb==1.4.3
python -m sona.models tiny
python -m sona.models base
python -m sona.models small
python -m sona.models turbo
python -m benchmarks.prepare_sample
python -m benchmarks.measure .checks/clean.wav .checks/reference.txt --models tiny base small turbo > .checks/clean.jsonl
python -m benchmarks.measure .checks/noise.wav .checks/reference.txt --models tiny base small turbo > .checks/noise.jsonl
python -m benchmarks.check .checks/clean.jsonl .checks/noise.jsonl
```

Use a shell that writes UTF-8 such as PowerShell 7 or Bash. The checks compare your two runs against example thresholds. Results depend on the speaker, recording and hardware.

The heavy downloads are optional. Remove the corresponding models from the commands to save space. For your own local pair use `python -m benchmarks.measure recording.mp4 reference.txt --language fr --models base small`. Provide a UTF-8 human transcript in spoken order without speaker labels or times. Use short matched excerpts. The exact edit-distance implementation is quadratic in word count. Do not publish private inputs.

## Test construction

The sample uses the first 12 IDs sorted lexically in the [Hugging Face test subset](https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy) of [LibriSpeech, Panayotov et al.](https://www.openslr.org/12/). The script verifies a pinned Parquet checksum, decodes utterances 1272-128104-0000 through 0011, appends 250 ms of silence per item and scales peak amplitude to 0.75. It creates a paired 10 dB signal-to-noise version with Gaussian white noise, seed 42. Audio and reference text stay under ignored `.checks/`. Synthetic white noise does not simulate real conversation, music, reverberation or overlapping voices.

English is fixed. The worker uses VAD, word timestamps, automatic CPU sizing, beam 1 for Tiny and 3 for other models. One fresh process per file includes initialization, model verification, decoding and alignment. The file cache may be warm. The monitor samples aggregate resident memory of the process tree approximately every 50 ms plus sampling overhead. This can miss short peaks, count shared pages twice and add CPU load. The displayed profile is a snapshot before the series. Each worker checks free memory again. Window size can vary under pressure. Compare product configurations, not isolated neural models.

Word error rate (WER) is the minimum total of substitutions, insertions and deletions divided by reference words. Both strings undergo Unicode NFKC, case folding, apostrophe normalization and punctuation splitting. Numbers, abbreviations and alternative spellings are not canonicalized. Report exact names and amounts separately. This tokenizer is unsuitable for scripts without explicit word boundaries. Use a separately declared character-error or language-aware protocol there.

Real-time factor (RTF) is processing seconds divided by recording seconds. Below 1 means faster than playback. Valid cue times checks ordering, non-overlap and bounds, never acoustic alignment. Runtime failures exit with an error rather than a misleading good score. The capture temporarily buffers worker events in an OS temporary file and closes it after each run. Do not supply sensitive material on a shared machine.

[Back to the development guide](../../../docs/development.md)
