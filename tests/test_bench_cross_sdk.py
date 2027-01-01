"""Tests for cross-SDK benchmark harness fallback and real runners (v0.3.0)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest


def _load_bench_module() -> ModuleType:
    bench_path = Path(__file__).resolve().parent.parent / "bench" / "cross_sdk_table.py"
    spec = importlib.util.spec_from_file_location("cross_sdk_table", bench_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cross_sdk_table_runs_without_qualtran(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    mod = _load_bench_module()
    monkeypatch.setattr(mod, "_probe_qualtran", lambda: False)
    monkeypatch.setattr(mod, "_probe_azure_quantum", lambda: False)
    md = mod.build_table_markdown()
    captured = capsys.readouterr()
    assert "Qualtran not installed — skipping external comparison" in captured.out
    assert "qiskit-pqc-resource (Toffoli / qubits)" in md
    assert "Qualtran" in md
    assert "Azure" in md
    assert "runtime_ms" in md
    assert "QuantumNTT_FIPS203" in md
    assert "KeccakF" in md


def test_cross_sdk_table_runs_with_qualtran_skipped() -> None:
    mod = _load_bench_module()
    if mod._probe_qualtran():
        pytest.skip("Qualtran is installed; fallback skip test not applicable")
    md = mod.build_table_markdown()
    assert "| N/A |" in md


def test_cross_sdk_table_uses_qualtran_when_installed() -> None:
    mod = _load_bench_module()
    if not mod._probe_qualtran():
        pytest.skip("Qualtran not installed")
    md = mod.build_table_markdown()
    ntt_lines = [line for line in md.splitlines() if line.startswith("| QuantumNTT_FIPS203 |")]
    assert len(ntt_lines) == 1
    cols = [c.strip() for c in ntt_lines[0].split("|")]
    # cols[4] is Qualtran column ("<toffoli> / <qubits>")
    assert cols[4] != "N/A"
    assert " / " in cols[4]
    left, right = cols[4].split(" / ", maxsplit=1)
    assert int(left) > 0 and int(right) > 0


def test_cross_sdk_table_uses_azure_when_installed() -> None:
    mod = _load_bench_module()
    if not mod._probe_azure_quantum():
        pytest.skip("qdk.qsharp not installed")
    md = mod.build_table_markdown()
    ntt_lines = [line for line in md.splitlines() if line.startswith("| QuantumNTT_FIPS203 |")]
    assert len(ntt_lines) == 1
    cols = [c.strip() for c in ntt_lines[0].split("|")]
    # cols[5] is Azure column ("<cczCount> / <numQubits>")
    assert cols[5] != "N/A"
    assert " / " in cols[5]
    left, right = cols[5].split(" / ", maxsplit=1)
    assert int(left) > 0 and int(right) > 0


def test_azure_ccz_normalized_to_toffoli() -> None:
    mod = _load_bench_module()
    if not mod._probe_azure_quantum():
        pytest.skip("qdk.qsharp not installed")
    res = mod.run_azure_qre_reference(8)
    assert res is not None
    assert res["toffoli"] == res["ccz_count"]
    assert res["toffoli"] > 0
    md = mod.build_table_markdown()
    assert "cczCount normalized as Toffoli-class" in md
