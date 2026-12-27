# Intelligent Sales Analytics Platform

Generate repeatable sales data, then upload a dataset to a local FastAPI service.
The generator can seed demand spikes separately from invalid rows, so a later
cleaning step can be checked against a known result.

The current release covers generation and file intake. The ETL package is a
placeholder. The API keeps its dataset index in memory and stores uploaded files
on disk. Use one worker for local development. Restarting it clears the index
while leaving the files on disk.

## Install

Use Python 3.12 or newer. Run these commands from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` in place
of the `source` command. The source package is lowercase `scripts` on all systems.

## Generate a sample

```bash
generate-sales --rows 1000 --seed 42 --profile patterned --dirty-rate 0.05 --anomaly-days 2 --output storage/demo.csv
```

This writes 1,000 data rows to `storage/demo.csv` and a generation report to
`storage/demo.csv.manifest.json`. Expect 950 clean rows, 50 deliberately invalid
rows and two dates with increased demand. Demand spikes are valid business events.
The report lists their dates separately from the row errors.

Choose a new output name to keep previous results. Reusing the same output path
replaces the CSV and its report. Use `python -m scripts.generate_dataset --help`
to see the options. The generator produces CSV. The JSON manifest describes the
run and is not a sales dataset.

## Run the API

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the interactive API docs](http://127.0.0.1:8000/docs) or use another
terminal in the repository root.

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS -F 'file=@storage/demo.csv;type=text/csv' http://127.0.0.1:8000/api/v1/datasets
curl -fsS http://127.0.0.1:8000/api/v1/datasets
```

The health response is `{"status":"ok"}`. Upload returns HTTP 201 and a dataset
ID. Pass the ID to `GET /api/v1/datasets/{dataset_id}` to read the metadata or
`DELETE /api/v1/datasets/{dataset_id}` to remove that upload. The original
generated CSV is separate from the uploaded copy.

The upload service checks the filename, media type, size, UTF-8 encoding and
initial structure of CSV or JSON. Full sales schema validation and row cleaning
are outside this release.

## Configuration

Set environment variables in the shell before starting the process. The project
does not load a local `.env` file automatically.

| Variable | Default | Meaning |
| --- | --- | --- |
| `STORAGE_DIR` | `storage` | Nonblank root for uploads and default generator output |
| `LOG_LEVEL` | `INFO` | DEBUG, INFO, WARNING, ERROR or CRITICAL |
| `MAX_UPLOAD_BYTES` | `268435456` | Maximum file size in bytes |
| `UPLOAD_CHUNK_BYTES` | `1048576` | Bytes read per storage operation |

Both byte settings must be positive integers. The HTTP request limit allows
another 64 KiB for multipart overhead. The file limit stays the same.

## Verify the checkout

```bash
ruff check .
ruff format --check .
python -m pytest -q
python -m build
```

The build produces a source archive and wheel under `dist/`. The GitHub Actions
workflow runs these checks on Linux and installs the wheel in a fresh environment.
It runs the CLI outside the checkout to catch missing modules in the distribution.
