# ReportRiser

> Turn a plain list of dicts into publication-ready reports in seven formats: CSV, TXT, JSON, XML, HTML, Markdown, and PDF.

```mermaid
flowchart LR
    subgraph inputs["Input data"]
        rows["list of dicts"]
        jsonin[".json file"]
        csvin[".csv file"]
    end

    dash["dashboard.py<br/>interactive menu / --demo"]
    gen["ReportRiser<br/>Report_Generator"]

    subgraph outputs["./reports (metadata header on each)"]
        csv["CSV"]
        txt["TXT"]
        json["JSON"]
        xml["XML"]
        html["HTML"]
        md["Markdown"]
        pdf["PDF (needs reportlab)"]
    end

    rows --> gen
    jsonin --> gen
    csvin --> gen
    dash --> gen
    gen --> csv
    gen --> txt
    gen --> json
    gen --> xml
    gen --> html
    gen --> md
    gen --> pdf
```

The `dashboard.py` CLI is a thin, friendly front end: it feeds sample or
loaded data into the same `Report_Generator` and previews whatever it writes.

## The idea

ReportRiser is a small, dependency-light report engine. You hand it a
`list[dict]` (rows) and it writes a well-formed report in whichever format you
ask for. The six text formats use only the Python standard library; PDF is the
only format that needs a third-party package (`reportlab`), imported lazily so
the other six keep working without it.

Every report carries a metadata header (generation timestamp, user, hostname,
OS, plus any custom fields you pass), values are safely escaped per format
(HTML-escaped cells, Markdown pipe/newline escaping, XML with illegal element
names handled), and filenames auto-increment so you never clobber an existing
report.

```
   list[dict]  ──►  Report_Generator  ──►  ./reports/
   (your rows)        │                      ReportCSV.csv
                      ├─ CSV_GenerateReport   ReportText.txt
                      ├─ TXT_GenerateReport   ReportJSON.json
                      ├─ JSON_GenerateReport  ReportXML.xml
                      ├─ XML_GenerateReport   ReportHTML.html
                      ├─ HTML_GenerateReport  ReportMD.md
                      ├─ MD_GenerateReport    ReportPDF.pdf
                      └─ PDF_GenerateReport   (each with metadata header)
```

## Features

- Seven output formats from one data source: **CSV, TXT, JSON, XML, HTML,
  Markdown, PDF**.
- Metadata header on every report (timestamp, user, hostname, OS, plus custom
  fields).
- Safe by construction: HTML escaping, Markdown pipe/newline escaping, XML that
  tolerates illegal key names, and empty-data guards that skip file creation.
- Non-clobbering output: `Report(1).csv`, `Report(2).csv`, ... when a name
  already exists.
- Optional per-report filtering and sorting via `filter_func` / `sort_key`.
- Load input from `.json` (a list, or `{"data": [...]}`) or `.csv`.
- Graceful PDF degradation: if `reportlab` is missing, PDF is skipped with a
  clear message and the other formats still run.
- A polished `dashboard.py` CLI (rich UI with plain-ANSI fallback) driving all
  of the above.

## Quickstart

```bash
pip install -r requirements.txt
python3 dashboard.py          # interactive menu
python3 dashboard.py --demo   # scripted, non-interactive showcase
```

Representative `python3 dashboard.py --demo` output (trimmed):

```
╔════════════════════════════════════════════════════════════════════════╗
║ ReportRiser                                                              ║
║ Turn a list of dicts into CSV / TXT / JSON / XML / HTML / Markdown / PDF ║
╚════════════════════════════════════════════════════════════════════════╝
╭──────────────────────────── Status ────────────────────────────╮
│   Formats              CSV, TXT, JSON, XML, HTML, MD, PDF        │
│   Sample datasets      employees, servers, sales                │
│   Output dir           ./reports                                │
│   Files in ./reports   0                                        │
│   PDF backend          available                                │
│   Rich UI              on                                        │
╰─────────────────────────────────────────────────────────────────╯

      Dataset: employees (4 rows)
  Dept    │ Name  │ Role     │ Salary
  R&D     │ Alice │ Engineer │ 95000
  Product │ Bob   │ Designer │ 82000
  ...

Generating all formats:
OK CSV   -> ReportCSV.csv
OK TXT   -> ReportText.txt
OK JSON  -> ReportJSON.json
OK XML   -> ReportXML.xml
OK HTML  -> ReportHTML.html
OK MD    -> ReportMD.md
OK PDF   -> ReportPDF.pdf

Round-trip load of generated JSON:
OK reloaded 4 rows from ReportJSON.json

OK Demo complete: generated 7 reports [CSV, HTML, JSON, MD, PDF, TXT, XML]
```

The `--demo` writes into a temp directory and cleans up after itself, so it
leaves no artifacts and exits 0 in a couple of seconds.

## Usage

### Dashboard

```bash
python3 dashboard.py          # menu: pick a sample dataset, choose one or ALL
                              # formats, generate into ./reports, preview output
python3 dashboard.py --demo   # non-interactive end-to-end showcase
python3 dashboard.py --help   # argparse help
```

The menu is EOF/pipe-safe: `python3 dashboard.py < /dev/null` exits promptly.

<!-- Screenshot slot: drop an image at docs/screenshots/dashboard.png and
     uncomment the line below to show the dashboard in action.
![ReportRiser dashboard](docs/screenshots/dashboard.png)
-->


### Library API

```python
from ReportRiser import Report_Generator

rows = [{"Name": "Alice", "Age": 28}, {"Name": "Bob", "Age": 35}]
gen = Report_Generator(configure_logging=False)

# Each method returns the absolute path it wrote (or None on skip/error).
path = gen.HTML_GenerateReport(rows, output_dir="reports", interactive=False,
                               custom_metadata={"Project": "Demo"})

# Optional filtering / sorting:
gen.CSV_GenerateReport(rows, output_dir="reports", interactive=False,
                       filter_func=lambda r: r["Age"] >= 30,
                       sort_key=lambda r: r["Age"])
```

Available methods: `CSV_GenerateReport`, `TXT_GenerateReport`,
`JSON_GenerateReport`, `XML_GenerateReport`, `HTML_GenerateReport`,
`MD_GenerateReport`, `PDF_GenerateReport`. All share the signature
`(Data, filename=None, output_dir=None, interactive=True, custom_metadata=None,
filter_func=None, sort_key=None)`.

### Original CLI (ReportRiser.py)

```bash
python3 ReportRiser.py --input data.json --format csv --format pdf \
        --output-dir reports --non-interactive
python3 ReportRiser.py --format all --non-interactive   # built-in sample data
```

## Testing

```bash
python3 -m pytest -q
```

Currently **24 passing** tests, covering every generator, escaping/sanitization
regressions, the input loaders, the `ReportRiser.py` CLI, plus dashboard
`--demo` exit-0 and EOF-safety checks.

## Project layout

```
ReportRiser/
├── dashboard.py          # polished CLI dashboard (interactive + --demo)
├── ReportRiser.py        # Report_Generator class + CLI (main entry point)
├── ReportGenerator.py    # backward-compatible shim re-exporting Report_Generator
├── test_reportriser.py   # pytest suite
├── requirements.txt      # reportlab (PDF), rich (optional UI)
├── reports/              # generated reports land here
└── README.md
```

## Requirements / optional dependencies

- **Python 3.8+**. The six text formats (CSV/TXT/JSON/XML/HTML/Markdown) need
  only the standard library.
- **`reportlab`** — required only for PDF reports. Without it, PDF generation
  logs a clear message and is skipped; the other formats are unaffected.
- **`rich`** (optional) — enables the branded dashboard UI (banner, tables,
  colored menu). If absent, `dashboard.py` falls back to clean plain-ANSI
  output.

---

Built by **Kassam Dakhlalah** - Robotics & AI Developer, Dubai UAE. 
Portfolio: **[kassam-dakhlalah.com](https://kassam-dakhlalah.com)** | [CV](https://kassam-dakhlalah.com/assets/Kassam-Dakhlalah-CV.pdf)
