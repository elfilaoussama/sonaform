# Reproducing the extended validation

Run from the project root in PowerShell with the same Windows Python 3.12 environment as the pilot. This run needs only Nano and the full Cohere reviewer. Reserve about 12 GiB in a private folder. Review the source terms in [the study](validation.md) before use. The scripts fetch pinned revisions of public datasets. Keep all speech, references and raw outputs local.

```powershell
$env:VAL = Join-Path $env:LOCALAPPDATA ("SonaformValidation-" + [guid]::NewGuid())
$env:BENCH = $env:VAL
$env:NANO_DIR = Join-Path $env:VAL "nano"
$env:PYTHONPATH = ".;benchmarks;$env:VAL/lib"
$env:PYTHONUTF8 = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "3"
$env:HF_HUB_OFFLINE = "1"
$python = ".venv/Scripts/python.exe"
uv pip install --target "$env:VAL/lib" --python $python --only-binary :all: --no-deps pyarrow==20.0.0
& $python -m unittest discover -s benchmarks -p "test_*.py"
& $python -c "from sona import nano; from precision_models import download, FULL; import os, pathlib; nano.ROOT=pathlib.Path(os.environ['NANO_DIR']); assert nano.prepare(lambda *_:True,print); download('full',FULL,lambda f:'_q4.' in f or f in ['config.json','generation_config.json','processor_config.json','preprocessor_config.json','tokenizer.json'])"
& $python benchmarks/validation_sources.py
& $python benchmarks/validation_data.py
```

Check for errors. Disconnect networking for the following inference and scoring steps. The scripts write one prediction per clip. They skip matching completed rows when restarted. Use fresh folders for independent measurements.

```powershell
foreach ($stage in "nano","review") {
    & $python -u benchmarks/validation_run.py $stage
    if ($LASTEXITCODE) { throw "Failed during $stage" }
}
& $python benchmarks/validation_score.py
```

The trial started the Arabic baseline as soon as read data was available and processed its conversation supplement in a second worker before routing. The reproduction sequence prepares all inputs first. Accordingly, baseline order and setup times can differ. Validate counts, checksums and decisions before comparing timings. The aggregate outputs are validation.csv and validation-results.json. The JSON also includes process peaks, setup times, empty-output counts and the exploratory audit. Individual predictions are private and outside the Git working tree.

The repository snapshot uses aggregate tables only. Run `python benchmarks/report.py` to rebuild the standard table and `python -m unittest discover -s benchmarks` to check it. The study-specific memory peaks in the report refer to the original test machine.
