"""pytest suite for ReportRiser."""
import importlib
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ReportRiser import Report_Generator, _os_string, _md_escape, main, _load_input


SAMPLE = [{"Name": "Alice", "Age": 28}, {"Name": "Bob", "Age": 35}]


@pytest.fixture
def gen():
    # Disable global logging config so importing/using the lib is side-effect free.
    return Report_Generator(configure_logging=False)


# ---------------------------------------------------------------------------
# Smoke / import tests for every module
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mod", ["ReportRiser", "ReportGenerator"])
def test_module_imports(mod):
    importlib.import_module(mod)


def test_reportgenerator_reexports_same_class():
    import ReportGenerator
    import ReportRiser
    assert ReportGenerator.Report_Generator is ReportRiser.Report_Generator


# ---------------------------------------------------------------------------
# Pure-logic helpers
# ---------------------------------------------------------------------------
def test_os_string_never_empty():
    s = _os_string()
    assert isinstance(s, str) and s.strip()


def test_md_escape_pipes_and_newlines():
    assert _md_escape("a|b") == "a\\|b"
    assert _md_escape("line1\nline2") == "line1 line2"
    assert _md_escape("a\\b") == "a\\\\b"


def test_unique_filename_collision(gen, tmp_path):
    f1 = tmp_path / "r.txt"
    f1.write_text("x")
    result = gen._get_unique_filename(str(f1))
    assert result != str(f1)
    assert result.endswith("r(1).txt")


def test_process_data_filter_and_sort(gen):
    data = [{"n": 3}, {"n": 1}, {"n": 2}]
    out = gen._process_data(data, filter_func=lambda d: d["n"] != 2, sort_key=lambda d: d["n"])
    assert [d["n"] for d in out] == [1, 3]


# ---------------------------------------------------------------------------
# Each generator writes a file and returns its path
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("method,ext", [
    ("CSV_GenerateReport", ".csv"),
    ("TXT_GenerateReport", ".txt"),
    ("JSON_GenerateReport", ".json"),
    ("XML_GenerateReport", ".xml"),
    ("HTML_GenerateReport", ".html"),
    ("MD_GenerateReport", ".md"),
])
def test_generator_writes_and_returns_path(gen, tmp_path, method, ext):
    path = getattr(gen, method)(SAMPLE, filename="out" + ext, output_dir=str(tmp_path),
                                interactive=False)
    assert path is not None
    assert os.path.isfile(path)
    assert path.endswith(ext)
    assert os.path.getsize(path) > 0


def test_empty_data_skips_file(gen, tmp_path):
    path = gen.CSV_GenerateReport([], filename="empty.csv", output_dir=str(tmp_path),
                                  interactive=False)
    assert path is None
    assert not (tmp_path / "empty.csv").exists()


def test_json_metadata_and_data(gen, tmp_path):
    path = gen.JSON_GenerateReport(SAMPLE, filename="d.json", output_dir=str(tmp_path),
                                   interactive=False, custom_metadata={"k": "v"})
    obj = json.loads(open(path).read())
    assert obj["data"] == SAMPLE
    assert obj["metadata"]["k"] == "v"
    assert obj["metadata"]["generated_by"]  # non-empty, no getlogin crash


# ---------------------------------------------------------------------------
# Escaping / sanitization regression tests
# ---------------------------------------------------------------------------
def test_html_escapes_injection(gen, tmp_path):
    data = [{"payload": "<script>alert(1)</script>"}]
    path = gen.HTML_GenerateReport(data, filename="x.html", output_dir=str(tmp_path),
                                   interactive=False)
    content = open(path, encoding="utf-8").read()
    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;" in content


def test_xml_handles_illegal_key_names(gen, tmp_path):
    # Keys that would be invalid XML element names must not crash the report.
    data = [{"1st": "a", "a/b": "c", "name!": "d"}]
    path = gen.XML_GenerateReport(data, filename="x.xml", output_dir=str(tmp_path),
                                  interactive=False, custom_metadata={"2 bad": "z"})
    assert path is not None
    tree = ET.parse(path)  # must be well-formed XML
    names = {e.get("name") for e in tree.iter("field")}
    assert {"1st", "a/b", "name!", "2 bad"} <= names


def test_md_pipe_does_not_add_columns(gen, tmp_path):
    data = [{"col": "a|b|c"}]
    path = gen.MD_GenerateReport(data, filename="x.md", output_dir=str(tmp_path),
                                 interactive=False)
    content = open(path, encoding="utf-8").read()
    assert "a\\|b\\|c" in content


# ---------------------------------------------------------------------------
# PDF: works if reportlab present, degrades gracefully otherwise
# ---------------------------------------------------------------------------
def test_pdf_generation(gen, tmp_path):
    path = gen.PDF_GenerateReport(SAMPLE, filename="r.pdf", output_dir=str(tmp_path),
                                  interactive=False)
    try:
        import reportlab  # noqa: F401
    except ImportError:
        assert path is None  # degraded gracefully
    else:
        assert path is not None and os.path.isfile(path)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def test_load_input_json(tmp_path):
    p = tmp_path / "in.json"
    p.write_text(json.dumps(SAMPLE))
    assert _load_input(str(p)) == SAMPLE


def test_load_input_csv(tmp_path):
    p = tmp_path / "in.csv"
    p.write_text("Name,Age\nAlice,28\n")
    rows = _load_input(str(p))
    assert rows == [{"Name": "Alice", "Age": "28"}]


def test_cli_main_generates_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    inp = tmp_path / "data.json"
    inp.write_text(json.dumps(SAMPLE))
    rc = main(["--input", str(inp), "--format", "csv", "--format", "md",
               "--output-dir", str(tmp_path / "out"), "--non-interactive"])
    assert rc == 0
    out = tmp_path / "out"
    assert (out / "ReportCSV.csv").exists()
    assert (out / "ReportMD.md").exists()


# ---------------------------------------------------------------------------
# Dashboard: --demo runs the real features end-to-end and exits 0; the menu
# is EOF/pipe safe and exits promptly when stdin is closed.
# ---------------------------------------------------------------------------
_ROOT = os.path.dirname(os.path.abspath(__file__))
_DASH = os.path.join(_ROOT, "dashboard.py")


def test_dashboard_demo_exits_zero():
    proc = subprocess.run(
        [sys.executable, _DASH, "--demo"],
        capture_output=True, text=True, timeout=30, cwd=_ROOT)
    assert proc.returncode == 0, proc.stderr
    assert "Traceback" not in proc.stderr
    assert "Demo complete" in proc.stdout


def test_dashboard_eof_safe_and_prompt():
    start = time.time()
    proc = subprocess.run(
        [sys.executable, _DASH],
        stdin=subprocess.DEVNULL, capture_output=True, text=True,
        timeout=12, cwd=_ROOT)
    elapsed = time.time() - start
    assert proc.returncode == 0
    assert elapsed < 12
    # Bounded output.
    assert len(proc.stdout) < 1_000_000
