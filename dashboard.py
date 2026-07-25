#!/usr/bin/env python3
"""ReportRiser dashboard - a polished CLI for the multi-format report generator.

Modes
-----
    python3 dashboard.py            interactive menu loop (EOF/pipe safe)
    python3 dashboard.py --demo     scripted, non-interactive showcase (exits 0)
    python3 dashboard.py --help     argparse help

Every menu action drives the REAL ``Report_Generator`` from ReportRiser.py and
shows the files it actually wrote plus a short preview.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile

# Make sure we can import the sibling library no matter the CWD.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from ReportRiser import Report_Generator, _FORMAT_METHODS, _load_input  # noqa: E402

APP_NAME = "ReportRiser"
TAGLINE = "Turn a list of dicts into CSV / TXT / JSON / XML / HTML / Markdown / PDF"
REPORTS_DIR = os.path.join(_HERE, "reports")
FORMATS = list(_FORMAT_METHODS)  # csv, txt, json, xml, html, md, pdf

# --------------------------------------------------------------------------
# Built-in sample datasets (list-of-dicts, exactly what the library consumes).
# --------------------------------------------------------------------------
SAMPLE_DATASETS = {
    "employees": [
        {"Name": "Alice", "Role": "Engineer", "Dept": "R&D", "Salary": 95000},
        {"Name": "Bob", "Role": "Designer", "Dept": "Product", "Salary": 82000},
        {"Name": "Carol", "Role": "Manager", "Dept": "R&D", "Salary": 120000},
        {"Name": "Dan", "Role": "Analyst", "Dept": "Finance", "Salary": 71000},
    ],
    "servers": [
        {"Host": "web-01", "CPU%": 42, "Mem%": 61, "Status": "OK"},
        {"Host": "web-02", "CPU%": 88, "Mem%": 79, "Status": "WARN"},
        {"Host": "db-01", "CPU%": 33, "Mem%": 90, "Status": "WARN"},
    ],
    "sales": [
        {"Product": "Widget", "Region": "EMEA", "Units": 320, "Revenue": 12800},
        {"Product": "Gadget", "Region": "APAC", "Units": 210, "Revenue": 18900},
        {"Product": "Gizmo", "Region": "AMER", "Units": 150, "Revenue": 9750},
    ],
}

# --------------------------------------------------------------------------
# Optional rich UI with a clean plain-ANSI fallback.
# --------------------------------------------------------------------------
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt
    from rich import box
    _console = Console()
    HAVE_RICH = True
except Exception:  # pragma: no cover - exercised only when rich is missing
    _console = None
    HAVE_RICH = False


def _c(text: str, color: str = "") -> str:
    """Colorize for the plain-ANSI fallback."""
    codes = {"green": "32", "red": "31", "cyan": "36", "yellow": "33",
             "magenta": "35", "bold": "1", "dim": "2"}
    if not color or not sys.stdout.isatty():
        return text
    return f"\033[{codes.get(color, '0')}m{text}\033[0m"


def out(text: str = "") -> None:
    if HAVE_RICH:
        _console.print(text)
    else:
        print(text)


def ok(text: str) -> None:
    out(f"[bold green]OK[/] {text}" if HAVE_RICH else _c("OK ", "green") + text)


def err(text: str) -> None:
    out(f"[bold red]ERR[/] {text}" if HAVE_RICH else _c("ERR ", "red") + text)


def banner() -> None:
    if HAVE_RICH:
        _console.print(Panel.fit(
            f"[bold magenta]{APP_NAME}[/]\n[dim]{TAGLINE}[/]",
            border_style="magenta", box=box.DOUBLE))
    else:
        line = "=" * 62
        print(_c(line, "magenta"))
        print(_c(f"  {APP_NAME}", "bold"))
        print(f"  {TAGLINE}")
        print(_c(line, "magenta"))


def status_panel() -> None:
    n = len([f for f in os.listdir(REPORTS_DIR)]) if os.path.isdir(REPORTS_DIR) else 0
    try:
        import reportlab  # noqa: F401
        pdf = "available"
    except Exception:
        pdf = "missing (install reportlab)"
    rows = [
        ("Formats", ", ".join(f.upper() for f in FORMATS)),
        ("Sample datasets", ", ".join(SAMPLE_DATASETS)),
        ("Output dir", "./reports"),
        ("Files in ./reports", str(n)),
        ("PDF backend", pdf),
        ("Rich UI", "on" if HAVE_RICH else "off (plain fallback)"),
    ]
    if HAVE_RICH:
        t = Table(show_header=False, box=box.SIMPLE, expand=False)
        t.add_column(style="cyan", no_wrap=True)
        t.add_column(style="white")
        for k, v in rows:
            t.add_row(k, v)
        _console.print(Panel(t, title="Status", border_style="cyan"))
    else:
        print(_c("\n-- Status --", "cyan"))
        for k, v in rows:
            print(f"  {k:20} {v}")
        print()


def preview_dataset(name: str, data: list) -> None:
    if HAVE_RICH:
        cols = sorted(set().union(*(d.keys() for d in data)))
        t = Table(title=f"Dataset: {name} ({len(data)} rows)", box=box.MINIMAL_HEAVY_HEAD)
        for c in cols:
            t.add_column(str(c), style="white")
        for row in data:
            t.add_row(*[str(row.get(c, "")) for c in cols])
        _console.print(t)
    else:
        print(_c(f"Dataset: {name} ({len(data)} rows)", "yellow"))
        for row in data:
            print("  " + ", ".join(f"{k}={v}" for k, v in row.items()))


def file_preview(path: str, max_lines: int = 8) -> None:
    """Show a short text preview of a generated report (skips binary PDF)."""
    if path.lower().endswith(".pdf"):
        out(f"    [dim](binary PDF, {os.path.getsize(path)} bytes)[/]"
            if HAVE_RICH else f"    (binary PDF, {os.path.getsize(path)} bytes)")
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except Exception as e:  # pragma: no cover
        err(f"could not preview {path}: {e}")
        return
    shown = lines[:max_lines]
    body = "\n".join("    " + ln for ln in shown)
    if len(lines) > max_lines:
        body += f"\n    ... ({len(lines) - max_lines} more lines)"
    if HAVE_RICH:
        _console.print(f"[dim]{body}[/]")
    else:
        print(body)


# --------------------------------------------------------------------------
# Core action: generate one or more formats and report what was written.
# --------------------------------------------------------------------------
def generate(data, formats, output_dir=REPORTS_DIR, custom_metadata=None,
             preview=True):
    """Run the real generator for each requested format. Returns list of paths."""
    if "all" in formats:
        formats = FORMATS
    gen = Report_Generator(configure_logging=False)
    created = []
    for fmt in formats:
        method = getattr(gen, _FORMAT_METHODS[fmt])
        path = method(data, output_dir=output_dir, interactive=False,
                      custom_metadata=custom_metadata)
        if path:
            created.append(path)
            rel = os.path.relpath(path, _HERE)
            shown = rel if not rel.startswith("..") else os.path.basename(path)
            ok(f"{fmt.upper():5} -> {shown}")
            if preview:
                file_preview(path)
        else:
            err(f"{fmt.upper():5} skipped (empty data or backend missing)")
    return created


# --------------------------------------------------------------------------
# Interactive helpers (EOF-safe input).
# --------------------------------------------------------------------------
def ask(prompt: str, default: str = "") -> str:
    """EOF/pipe-safe prompt. Raises EOFError to signal a clean exit."""
    if not sys.stdin.isatty():
        raise EOFError
    try:
        if HAVE_RICH:
            return Prompt.ask(prompt, default=default) if default else Prompt.ask(prompt)
        suffix = f" [{default}]" if default else ""
        val = input(f"{prompt}{suffix}: ").strip()
        return val or default
    except EOFError:
        raise
    except KeyboardInterrupt:
        raise


MENU = [
    ("Generate ONE format from a built-in sample", "one"),
    ("Generate ALL 7 formats from a built-in sample", "all"),
    ("Load a JSON/CSV file and generate reports", "load"),
    ("Preview a generated report", "preview"),
    ("Show status", "status"),
    ("Quit", "quit"),
]


def print_menu() -> None:
    if HAVE_RICH:
        t = Table(box=box.ROUNDED, show_header=False, border_style="magenta")
        t.add_column("#", style="bold cyan", justify="right")
        t.add_column("Action", style="white")
        for i, (label, _) in enumerate(MENU, 1):
            t.add_row(str(i), label)
        _console.print(t)
    else:
        print(_c("\nMenu:", "magenta"))
        for i, (label, _) in enumerate(MENU, 1):
            print(f"  {_c(str(i), 'cyan')}. {label}")


def pick_dataset() -> tuple[str, list]:
    names = list(SAMPLE_DATASETS)
    out("Available datasets: " + ", ".join(
        f"{i+1}={n}" for i, n in enumerate(names)))
    choice = ask("Pick dataset number or name", "1")
    if choice.isdigit() and 1 <= int(choice) <= len(names):
        name = names[int(choice) - 1]
    elif choice in SAMPLE_DATASETS:
        name = choice
    else:
        name = names[0]
    return name, SAMPLE_DATASETS[name]


def action_one() -> None:
    name, data = pick_dataset()
    preview_dataset(name, data)
    out("Formats: " + ", ".join(f"{i+1}={f}" for i, f in enumerate(FORMATS)))
    choice = ask("Pick a format number or name", "html")
    if choice.isdigit() and 1 <= int(choice) <= len(FORMATS):
        fmt = FORMATS[int(choice) - 1]
    elif choice in FORMATS:
        fmt = choice
    else:
        fmt = "html"
    generate(data, [fmt], custom_metadata={"Dataset": name})


def action_all() -> None:
    name, data = pick_dataset()
    preview_dataset(name, data)
    generate(data, ["all"], custom_metadata={"Dataset": name})


def action_load() -> None:
    path = ask("Path to a .json or .csv file")
    if not path:
        err("no path given")
        return
    if not os.path.isfile(path):
        err(f"file not found: {path}")
        return
    try:
        data = _load_input(path)
    except Exception as e:
        err(f"could not load: {e}")
        return
    if not data:
        err("file contained no rows")
        return
    preview_dataset(os.path.basename(path), data[:5])
    out("Formats: all, or comma-separated (e.g. csv,json,pdf)")
    choice = ask("Formats", "all")
    formats = ["all"] if choice.strip() == "all" else [
        f.strip() for f in choice.split(",") if f.strip() in FORMATS]
    if not formats:
        formats = ["all"]
    generate(data, formats, custom_metadata={"Source": os.path.basename(path)})


def action_preview() -> None:
    if not os.path.isdir(REPORTS_DIR):
        err("no ./reports directory yet - generate something first")
        return
    files = sorted(os.listdir(REPORTS_DIR))
    if not files:
        err("./reports is empty")
        return
    out("Files: " + ", ".join(f"{i+1}={f}" for i, f in enumerate(files)))
    choice = ask("Pick file number", "1")
    idx = int(choice) - 1 if choice.isdigit() else 0
    idx = max(0, min(idx, len(files) - 1))
    path = os.path.join(REPORTS_DIR, files[idx])
    out(_c(f"--- {files[idx]} ---", "yellow") if not HAVE_RICH
        else f"[yellow]--- {files[idx]} ---[/]")
    file_preview(path, max_lines=20)


def interactive() -> int:
    banner()
    status_panel()
    while True:
        print_menu()
        try:
            choice = ask("Choose an option", "6")
        except (EOFError, KeyboardInterrupt):
            out("\nGoodbye.")
            return 0
        action = None
        if choice.isdigit() and 1 <= int(choice) <= len(MENU):
            action = MENU[int(choice) - 1][1]
        else:
            action = choice.strip().lower()
        try:
            if action in ("quit", "q", "exit"):
                out("Goodbye.")
                return 0
            elif action == "one":
                action_one()
            elif action == "all":
                action_all()
            elif action == "load":
                action_load()
            elif action == "preview":
                action_preview()
            elif action == "status":
                status_panel()
            else:
                err(f"unknown option: {choice!r}")
        except (EOFError, KeyboardInterrupt):
            out("\nGoodbye.")
            return 0
        except Exception as e:  # never crash the loop
            err(f"action failed: {e}")


# --------------------------------------------------------------------------
# Demo mode: non-interactive end-to-end showcase, exits 0 quickly.
# --------------------------------------------------------------------------
def demo() -> int:
    banner()
    status_panel()
    out(_c("Running --demo: real reports into a temp dir\n", "cyan")
        if not HAVE_RICH else "[cyan]Running --demo: real reports into a temp dir[/]\n")

    tmp = tempfile.mkdtemp(prefix="reportriser_demo_")
    try:
        # 1) Preview the built-in 'employees' dataset.
        name = "employees"
        data = SAMPLE_DATASETS[name]
        preview_dataset(name, data)

        # 2) Generate ALL 7 formats end-to-end.
        out("\n" + (_c("Generating all formats:", "bold") if not HAVE_RICH
                    else "[bold]Generating all formats:[/]"))
        created = generate(data, ["all"], output_dir=tmp,
                           custom_metadata={"Dataset": name, "Mode": "demo"},
                           preview=False)

        # 3) Round-trip: load one of the generated files back via _load_input.
        out("\n" + (_c("Round-trip load of generated JSON:", "bold")
                    if not HAVE_RICH else "[bold]Round-trip load of generated JSON:[/]"))
        json_path = next((p for p in created if p.endswith(".json")), None)
        if json_path:
            reloaded = _load_input(json_path)
            ok(f"reloaded {len(reloaded)} rows from {os.path.basename(json_path)}")

        # 4) Show a preview of the Markdown report.
        md_path = next((p for p in created if p.endswith(".md")), None)
        if md_path:
            out("\n" + (_c("Markdown preview:", "bold") if not HAVE_RICH
                        else "[bold]Markdown preview:[/]"))
            file_preview(md_path, max_lines=10)

        # 5) Summary.
        exts = ", ".join(sorted(os.path.splitext(p)[1].lstrip(".").upper()
                                for p in created))
        out("")
        ok(f"Demo complete: generated {len(created)} reports [{exts}]")
        return 0
    finally:
        # Clean up temp artifacts.
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dashboard.py",
        description=f"{APP_NAME} - {TAGLINE}")
    p.add_argument("--demo", action="store_true",
                   help="Run a scripted non-interactive showcase and exit 0.")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            return demo()
        return interactive()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
