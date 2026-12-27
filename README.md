# ZoneRunner

## Purpose and Scope

ZoneRunner determines the ZVV tariff zones required for each destination for a list of
people and writes the result to an Excel file.

The workflow is:

1. The application reads people with a home address and one or more destinations from an
   Excel workbook.
2. The home address and destinations are geocoded using the Swisstopo search. If there are
   multiple matches, the address is selected in the console window.
3. For each destination, up to 10 public transport connections are retrieved via the Open
   Data interface.
4. The stops of the connections are mapped to the zones in the ZVV tariff-zone GeoPackage
   based on their coordinates.
5. For each destination, the connection with the most distinct zones is chosen. The zones
   are then written to the output file for each destination.

The application runs in the console and has no graphical user interface. A full run
requires network access to both external interfaces.

## Prerequisites

- Python `>= 3.10` (declared in `pyproject.toml`, package name `zone-runner`, version
  `0.1.0`).
- The Python packages listed in `requirements.txt`, in particular `openpyxl`, `pandas`,
  `geopandas`, `pyogrio`, `shapely`, `pyproj`, `requests`, and `pytest`.
- The tariff-zone file `gps_data/tarifzonen.gpkg`. It is used by default and contains the
  zones in the `zone` column and geometries in the `EPSG:2056` coordinate system.
- For a full program run: network access to `https://api3.geo.admin.ch` and
  `https://transport.opendata.ch`.
- For installation in editable mode: `setuptools>=61` as specified by the build system in
  `pyproject.toml`.
- For the optional Windows build via `build_win.bat`: a `.env-build` build environment with
  the project dependencies and PyInstaller.

## Installation and Program Startup

Run all commands from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
PYTHONPATH=src python -m main
```

Alternatively, install the project in editable mode and then start it through the `main`
module:

```bash
python -m pip install -e .
python -m main
```

The application uses fixed default paths in the repository root: `Input.xlsx` for input,
`Output.xlsx` for output, and `gps_data/tarifzonen.gpkg` for the tariff-zone file. Both
workbooks are listed in `.gitignore`.

## Input and Output Format

### Input

The input file is `Input.xlsx` with a worksheet named `Eingabe`. Row 1 contains the header
and is not evaluated; data starts in row 2. The columns are:

| Column | Content | Required |
| --- | --- | --- |
| A | Name | yes |
| B | Address | yes |
| C, D, … | Destinations | at least one destination |

The number of destinations may vary per person. Completely empty rows are skipped. Within
a data row, name, address, and at least one destination must be populated; empty cells at
the end of a row are allowed. Text values are trimmed of leading and trailing whitespace
before processing.

A complete example is available at
[examples/ZoneRunner_Eingabe_Beispiel_v2.xlsx](examples/ZoneRunner_Eingabe_Beispiel_v2.xlsx).

### Output

The output file is `Output.xlsx` with the worksheet `Auswertung`. The header row is:

`Name`, `Adresse`, `Zielort 1` … `Zielort n`, `Zonen 1` … `Zonen n`

Here `n` is the maximum number of destinations across all people read. The destination
columns are filled with each person's destinations, and the zone columns with the
corresponding zones. Each zone cell contains the zone numbers as a comma-separated list,
for example `110, 120`. The zone list for each destination is formed from the selected
connection.

The output file is only created as a new file. If `Output.xlsx` already exists, saving
aborts with a `FileExistsError` instead of overwriting the file. An existing output file
must therefore be removed or renamed before a new run.

The structure of the output file is shown in
[examples/ZoneRunner_Auswertung_Beispiel_v2.xlsx](examples/ZoneRunner_Auswertung_Beispiel_v2.xlsx);
in this example, the zone columns are empty.

## Running the Unit Tests

The unit tests use `pytest`. The VS Code configuration in `.vscode/settings.json` enables
test execution with pytest and disables the unittest runner; `.vscode/python.env` sets
`PYTHONPATH=src`. The pytest configuration in `pyproject.toml` adds `src` to the import
path and limits test discovery to `tests`.

The test command is:

```bash
python -m pytest -v
```

The tests use mocks and do not require a network connection.

## Architecture Documentation

The components and their dependencies are documented in
[doc/PROJECT_MAP.md](doc/PROJECT_MAP.md).
