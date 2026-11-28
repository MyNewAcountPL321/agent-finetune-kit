"""Wspolna konfiguracja pytest.

Dodaje katalog scripts/ do sys.path, zeby testy mogly importowac moduly
pipeline'u (refusal_filter, run_benchmark, run_benchmark_agent, ...).

Wszystkie testy w tym katalogu dzialaja BEZ GPU i bez modelu - dlatego mozna
je uruchamiac w GitHub Actions (patrz .github/workflows/ci.yml).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

BENCH = ROOT / "benchmark" / "benchmark.jsonl"
