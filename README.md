# <img src="docs/images/logo.png" width="40" alt=""> DataFlow v1.0.0

[![Tests](https://github.com/FabioSantagostino/DataFlow/actions/workflows/ci.yml/badge.svg)](https://github.com/FabioSantagostino/DataFlow/actions/workflows/ci.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-2463a6)](LICENSE)
[![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-176b58)](CHANGELOG.md)

DataFlow is an offline desktop app for combining, cleaning and exporting CSV and Excel workbooks. Inspect the results after each step and save a new file while keeping the imported files intact.

![Two orders files imported into DataFlow, showing 46 rows, seven missing cells and one duplicate](docs/images/import.png)

## What you can do

- Merge files by matching headers or keep all columns. Optionally track each row’s source.
- Find missing cells and duplicates, trim whitespace, fill gaps and remove empty rows.
- Filter, sort, rename and select columns. Convert quantities to numbers while keeping identifiers as text.
- Undo or redo changes, then export quoted CSV or XLSX with filters and a frozen header.

## Run locally

Use Python 3.12. From the project directory in Windows PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m dataflow
```

On Linux, create the environment with `python3.12 -m venv .venv` and use `.venv/bin/python` for the same commands. Qt requires local system libraries and a graphical session for interactive use.

## Try the sample orders

1. Choose **Import files** and select [February XLSX](demo/orders_february.xlsx) and [January CSV](demo/orders_january.csv). Keep **Strict columns** selected and source tracking off.
2. Run **Trim whitespace**, **Remove empty rows**, then **Remove duplicates**. Fill the missing Status with `Unknown`. The table now has 44 rows, six columns, no missing cells and no duplicates.

![Cleaned orders before type conversion, showing 44 rows and the activity history](docs/images/cleanup.png)

3. Convert Quantity and Revenue separately to **Integer**. Leave Order ID as text.
4. Export to a new XLSX file. Check that `0001` retains its zeros. Quantity totals 170 and Revenue totals 8,550.

For a different set of columns, try [inventory.xlsx](demo/inventory.xlsx) with **Union of columns**. See the [user guide](docs/USER_GUIDE.md) for shortcuts and file handling.

## Tests and validation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

Independent Windows validation of RC4 passed **189 tests**, including five offscreen Qt tests. Version 1.0.0 retains that application behavior. The [CI workflow](.github/workflows/ci.yml) runs tests on Windows and Linux. The independent result is separate from GitHub Actions. See [validation scope](docs/VALIDATION.md) and [project history](PROJECT_STATUS.md).

## Architecture

| Module | Responsibility |
| --- | --- |
| [io.py](dataflow/io.py) | CSV and XLSX parsing, validation and safe file replacement |
| [core.py](dataflow/core.py) | pandas transformations, type conversion and statistics |
| [gui.py](dataflow/gui.py) | PySide6 window, preview and background workers |
| [history.py](dataflow/history.py) | Undo and redo snapshots |

## Windows build

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1
```

The script installs build dependencies, checks them, runs tests and uses [PyInstaller](packaging/windows.spec). Keep the complete folder containing `dist\1.0.0\DataFlow\DataFlow.exe` together. This source release excludes binaries. Clean-machine deployment and Microsoft Excel rendering remain unverified.

## Known limitations

- The preview shows 1,000 rows. Operations use the full dataset in memory. Up to ten previous snapshots and synchronous dashboard scans can affect large datasets.
- CSV encoding and delimiter detection are heuristic. Spreadsheet software can reinterpret CSV text. The reference parser limits fields to 131,072 characters.
- XLSX imports stored values and cached formula results. Original workbook formatting, macros and formulas are omitted. Export rejects invalid XML text, cells above 32,767 characters and unsafe numeric precision.
- New files on non-Windows systems require hard links. Avoid external edits during a confirmed overwrite.

## Authorship and license

Fabio Santagostino developed DataFlow as an independent portfolio project with AI assistance for implementation, testing and documentation. The sample records are fictional. No client commission or commercial deployment is claimed.

The [MIT license](LICENSE) covers project material the author has the right to license. Third-party components retain their own terms. Windows executable redistribution requires a separate [dependency and licensing review](DEPENDENCIES.md).
