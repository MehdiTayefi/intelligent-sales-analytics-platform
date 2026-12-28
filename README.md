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
replaces the dataset and its report. Use `python -m scripts.generate_dataset --help` for options.

## Retail simulation

```bash
generate-sales --profile retail --rows 100000 --seed 42 --dirty-rate 0.05 --anomaly-days 15 --output storage/retail.json
```

Choose `.csv` or `.json` with the output filename. JSON is an array of orders written
one record at a time. Quantity is an integer. Price and discount are decimal strings.
The separate `<output>.manifest.json` describes the run. Upload the dataset itself.
Repeat with the same settings, Python and NumPy versions for reproducible results.

The original `uniform` and `patterned` profiles keep their 12 columns (schema 1).
`retail` adds `customer_segment` and `holiday` (schema 2). The following values
are simulation assumptions, not estimates from historical sales.

| Segment | Customer probability | Order weight per customer | Base probability |
| --- | ---: | ---: | ---: |
| occasional | 60% | 1 | 0.06 |
| regular | 30% | 3 | 0.13 |
| loyal | 10% | 6 | 0.20 |

Each customer keeps one segment. Each basket starts with one unit and has four
independent chances to add one more, each with probability `base + 0.8 * discount`.
Products retain their catalog popularity weights. Retail inherits the patterned
growth, seasonality and weekend effects. January 1 (new_year) and December 25–26
(christmas) double the date weight in UTC. Other days use `none`. Anomaly dates
multiply the weight by four and may overlap holidays. Total rows stay fixed.

`holiday_dates` lists calendar dates in range. `segment_rows` counts emitted rows,
including duplicates and invalid records. Use the manifest only for validation.
Keep anomaly labels out of forecasting features.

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
