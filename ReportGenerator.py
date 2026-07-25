"""Backward-compatible shim for the original stdlib-only report generator.

ReportGenerator.py used to contain its own (CSV/TXT/JSON-only) copy of
``Report_Generator``. That was a stale subset of the fuller implementation in
``ReportRiser.py`` and the two drifted apart. To avoid maintaining two copies of
the same class, this module now re-exports ``Report_Generator`` from
``ReportRiser``. The re-exported class is a strict superset of the old API:
``CSV_GenerateReport``/``TXT_GenerateReport``/``JSON_GenerateReport`` keep the
same ``(Data, filename=None, interactive=True, ...)`` signatures, plus the extra
XML/HTML/MD/PDF formats and optional keyword arguments.
"""

from ReportRiser import Report_Generator

__all__ = ["Report_Generator"]

if __name__ == "__main__":
    # Example usage (stdlib-only formats), preserved from the original script.
    generator = Report_Generator()
    sample_data = [{"Name": "John", "Age": 30}, {"Name": "Jane", "Age": 25}]
    generator.CSV_GenerateReport(sample_data, interactive=False)
    generator.TXT_GenerateReport(sample_data, interactive=False)
    generator.JSON_GenerateReport(sample_data, interactive=False)
