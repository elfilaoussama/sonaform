# Reproducing the Precision pilot

This Windows CPU experiment compares local speech recognition engines. It runs outside the app. Read the [benchmark report](../docs/precision-benchmark.md) for the decision, limitations and results.

## Setup

Use the Sonaform Python 3.12 environment from the development guide. The separate Qwen runtime is needed only for this experiment. Allow at least 15 GiB free on the test volume and 2 GiB in the repository for Turbo if absent. The setup downloads public weights and FLEURS audio. Check the dataset and model terms before reuse. No credentials are needed.

Run from the repository root in PowerShell. Use a fresh private folder each time. Results contain predictions and the data folder includes references and sound samples. Keep them local.

```powershell
$env:BENCH = Join-Path $env:LOCALAPPDATA ("SonaformBench-" + [guid]::NewGuid())
$env:NANO_DIR = Join-Path $env:BENCH "nano"
$env:PYTHONPATH = "."
$env:PYTHONUTF8 = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "3"
$env:HF_HUB_OFFLINE = "1"
$python = ".venv/Scripts/python.exe"
uv pip install --python $python --target "$env:BENCH/lib" --only-binary :all: --no-deps sherpa-onnx==1.13.7 sherpa-onnx-core==1.13.7
& $python -m unittest discover -s benchmarks -p test_precision.py
& $python benchmarks/precision_models.py
& $python benchmarks/precision_data.py
```

Check each command for errors before continuing. For a controlled replication, disconnect networking after setup, plug in the laptop, close competing applications, record power mode and thermal state, and let the machine cool between runs. Do not use the model downloads as timed work.

## Run

```powershell
foreach ($model in "nano", "turbo", "full", "qwen", "large-v3") {
    & $python benchmarks/precision_run.py $model
    if ($LASTEXITCODE) { throw "Worker failed for $model" }
    if ($model -eq "full") {
        & $python benchmarks/precision_run.py full second-full
        if ($LASTEXITCODE) { throw "Second pass failed" }
    }
}
& $python benchmarks/precision_score.py nano turbo full qwen large-v3 second-full replay-turbo replay-qwen replay-large-v3 qwen-clean
```

Each isolated worker writes one JSON line per successful utterance and refuses to overwrite previous runs. A low-memory exit (75) or a missing row invalidates that candidate. Keep failure logs. The scorer validates input hashes, computes word and character edit rates and writes `results.json` under `BENCH`. A replay combines cached predictions and measured per-clip durations. Only `second-full` runs a dedicated selective worker. Both passes run serially. Model setup includes imports and any checks the adapter performs. Memory uses the Windows process peak working set across all languages.

For a larger validation, use independent recordings, counterbalance model order, run at least three repeats per device and report timing distributions. Preserve one locked baseline and router. Use a separate development set for tuning. Keep a final speaker-disjoint test set sealed until the protocol is fixed.
