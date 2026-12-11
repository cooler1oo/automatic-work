#!/usr/bin/env python3
"""Contract, schema, weighted-criteria, blind-comparator, and quality-gate tests
adapted for the Antigravity-native eng-flow monorepo.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import jsonschema  # type: ignore[import-untyped]
import pytest
from referencing import Registry, Resource

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_ENG_SCRIPTS = REPO_ROOT / "modules/skill-engineering/scripts"
SCHEMAS_DIR = REPO_ROOT / "contracts/schemas"

if str(SKILL_ENG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_ENG_SCRIPTS))

from adapt_comparator import (  # type: ignore[import-not-found]  # noqa: E402
    adapt_comparator_pair,
)
from aggregate_benchmark import (  # type: ignore[import-not-found]  # noqa: E402
    classify_bucket,
    generate_benchmark,
)
from evaluate_quality_gates import (  # type: ignore[import-not-found]  # noqa: E402
    evaluate_gates,
)


def _build_schema_registry() -> Registry[Any]:
    reg: Registry[Any] = Registry()
    for sp in sorted(SCHEMAS_DIR.glob("*.schema.json")):
        obj = json.loads(sp.read_text(encoding="utf-8"))
        reg = reg.with_resource(sp.name, Resource.from_contents(obj))
    return reg


def _validate_against(schema_name: str, instance: dict[str, Any]) -> None:
    schema_obj = json.loads((SCHEMAS_DIR / schema_name).read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(
        schema_obj, registry=_build_schema_registry()
    )
    validator.validate(instance)


def _write_json(path: Path, obj: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def _make_structured_evals() -> dict[str, Any]:
    return {
        "skill_name": "demo-skill",
        "evals": [
            {
                "id": 1,
                "prompt": "Generate verified report",
                "criteria": [
                    {
                        "id": "crit-a",
                        "description": "Core output valid",
                        "weight": 2.0,
                        "core": True,
                        "critical": True,
                    },
                    {
                        "id": "crit-b",
                        "description": "Optional note included",
                        "weight": 1.0,
                        "core": False,
                        "critical": False,
                    },
                ],
            }
        ],
    }


def _make_grading(crit_a: str, crit_b: str, duration: float = 10.0) -> dict[str, Any]:
    return {
        "criterion_results": [
            {
                "criterion_id": "crit-a",
                "status": crit_a,
                "evidence": f"Observed {crit_a}",
            },
            {
                "criterion_id": "crit-b",
                "status": crit_b,
                "evidence": f"Observed {crit_b}",
            },
        ],
        "execution_metrics": {
            "total_tool_calls": 4,
            "output_chars": 500,
            "errors_encountered": 0,
        },
        "timing": {"total_duration_seconds": duration},
    }


def _make_good_review() -> dict[str, Any]:
    return {
        "skill_name": "demo-skill",
        "overall_score": 91.5,
        "critical_errors": 0,
        "gate_pass": True,
    }


def _make_good_trigger() -> dict[str, Any]:
    return {"tp": 9, "fn": 1, "tn": 10, "fp": 0}


# =====================================================================
# 1. Four-Bucket Classification Tests
# =====================================================================


@pytest.mark.parametrize(
    "baseline,with_skill,expected",
    [
        (0.90, 0.70, "D"),
        (0.90, 0.95, "C"),
        (0.70, 0.95, "A"),
        (0.70, 0.70, "B"),
        (0.80, 0.80, "C"),
        (0.79, 0.80, "A"),
        (0.80, 0.79, "D"),
        (0.79, 0.79, "B"),
    ],
)
def test_four_bucket_required_boundaries(
    baseline: float, with_skill: float, expected: str
) -> None:
    assert classify_bucket(baseline, with_skill) == expected


def test_four_bucket_exhaustive_exclusivity_and_invalid_inputs() -> None:
    valid_buckets = {"A", "B", "C", "D"}
    for b_int in range(0, 101):
        for w_int in range(0, 101):
            b, w = b_int / 100.0, w_int / 100.0
            res = classify_bucket(b, w)
            assert res in valid_buckets
            if w < b:
                assert res == "D"
            elif b >= 0.80:
                assert res == "C"
            elif w >= 0.80 and w > b:
                assert res == "A"
            else:
                assert res == "B"

    assert classify_bucket(None, 0.8) == "INSUFFICIENT_DATA"
    assert classify_bucket(0.8, None) == "INSUFFICIENT_DATA"
    assert classify_bucket(-0.1, 0.5) == "UNCLASSIFIED"
    assert classify_bucket(0.5, 1.2) == "UNCLASSIFIED"
    assert classify_bucket(float("nan"), 0.5) == "UNCLASSIFIED"
    assert classify_bucket(True, 0.5) == "UNCLASSIFIED"


# =====================================================================
# 2. Weighted Criteria & Hand-Computable Math Tests
# =====================================================================


def test_weighted_score_hand_computable_exact(tmp_path: Path) -> None:
    evals_path = _write_json(tmp_path / "evals.json", _make_structured_evals())
    for r in (1, 2, 3):
        _write_json(
            tmp_path / f"eval-1/with_skill/run-{r}/grading.json",
            _make_grading("PASS", "FAIL"),
        )
        _write_json(
            tmp_path / f"eval-1/without_skill/run-{r}/grading.json",
            _make_grading("FAIL", "PASS"),
        )

    bench = generate_benchmark(
        tmp_path,
        skill_name="demo-skill",
        executor_model="test-exec-v1",
        analyzer_model="test-judge-v1",
        evals_file=evals_path,
    )
    _validate_against("benchmark.schema.json", bench)
    assert bench["status"] == "COMPARABLE"
    assert bench["evidence_summary"]["criteria_mode"] == "STRUCTURED"
    ws = bench["criteria_analysis"]["weighted_score"]
    assert math.isclose(
        ws["by_configuration"]["with_skill"]["mean"], 2 / 3, rel_tol=1e-4
    )
    assert math.isclose(
        ws["by_configuration"]["without_skill"]["mean"], 1 / 3, rel_tol=1e-4
    )
    assert math.isclose(ws["paired_delta"], 1 / 3, rel_tol=1e-4)
    assert bench["criteria_analysis"]["core_acceptance"]["status"] == "PASS"
    assert (
        bench["criteria_analysis"]["critical_regression"]["status"] == "NO_REGRESSION"
    )


@pytest.mark.parametrize("bad_weight", [0, -1.5, "heavy", None, True])
def test_invalid_weights_rejected(tmp_path: Path, bad_weight: Any) -> None:
    evals = _make_structured_evals()
    evals["evals"][0]["criteria"][0]["weight"] = bad_weight
    evals_path = _write_json(tmp_path / "evals.json", evals)
    _write_json(
        tmp_path / "eval-1/with_skill/run-1/grading.json",
        _make_grading("PASS", "PASS"),
    )
    _write_json(
        tmp_path / "eval-1/without_skill/run-1/grading.json",
        _make_grading("FAIL", "FAIL"),
    )

    bench = generate_benchmark(tmp_path, evals_file=evals_path)
    assert bench["status"] == "INCONCLUSIVE"
    assert bench["criteria_analysis"]["criteria_mode"] == "INVALID"
    assert any("weight" in e for e in bench["notes"])


def test_duplicate_or_renamed_criterion_id_rejected(tmp_path: Path) -> None:
    evals = _make_structured_evals()
    evals["evals"][0]["criteria"].append(
        {
            "id": "crit-a",
            "description": "Duplicate ID",
            "weight": 1.0,
            "core": False,
            "critical": False,
        }
    )
    evals_path = _write_json(tmp_path / "evals.json", evals)
    _write_json(
        tmp_path / "eval-1/with_skill/run-1/grading.json",
        _make_grading("PASS", "PASS"),
    )
    bench = generate_benchmark(tmp_path, evals_file=evals_path)
    assert bench["status"] == "INCONCLUSIVE"
    assert any("duplicate criterion id" in e for e in bench["notes"])

    tmp2 = tmp_path / "renamed"
    evals2 = _write_json(tmp2 / "evals.json", _make_structured_evals())
    _write_json(
        tmp2 / "eval-1/with_skill/run-1/grading.json", _make_grading("PASS", "PASS")
    )
    bad_base = {
        "criterion_results": [
            {
                "criterion_id": "crit-a-RENAMED",
                "status": "FAIL",
                "evidence": "renamed",
            },
            {"criterion_id": "crit-b", "status": "FAIL", "evidence": "ok"},
        ]
    }
    _write_json(tmp2 / "eval-1/without_skill/run-1/grading.json", bad_base)
    bench2 = generate_benchmark(tmp2, evals_file=evals2)
    assert bench2["status"] == "INCONCLUSIVE"
    assert any("unknown criterion_id" in e for e in bench2["notes"])


def test_legacy_unweighted_data_not_fabricated(tmp_path: Path) -> None:
    legacy = {
        "expectations": [
            {"text": "Includes summary", "passed": True, "evidence": "ok"}
        ],
        "summary": {"passed": 1, "failed": 0, "total": 1, "pass_rate": 1.0},
    }
    for r in (1, 2, 3):
        _write_json(tmp_path / f"eval-1/with_skill/run-{r}/grading.json", legacy)
        _write_json(tmp_path / f"eval-1/without_skill/run-{r}/grading.json", legacy)
    bench = generate_benchmark(tmp_path)
    assert bench["evidence_summary"]["criteria_mode"] == "LEGACY_UNWEIGHTED"
    assert bench["criteria_analysis"]["weighted_score"]["paired_delta"] is None
    assert (
        bench["criteria_analysis"]["core_acceptance"]["status"] == "LEGACY_UNWEIGHTED"
    )
    gate = evaluate_gates(_make_good_review(), bench, _make_good_trigger())
    assert gate["status"] == "BLOCKED"
    assert gate["can_persist"] is False


# =====================================================================
# 3. Blind Comparator Adversarial Tests (all 10 scenarios)
# =====================================================================


def _write_comparator_pair(
    base_dir: Path,
    eval_id: int,
    run_num: int,
    winner: str,
    score_a: float,
    score_b: float,
    map_a: str = "with_skill",
    map_b: str = "without_skill",
    expectation_results: dict[str, Any] | None = None,
    criterion_results: dict[str, Any] | None = None,
    withheld: bool = True,
    leak_mapping_into_comp: bool = False,
) -> tuple[Path, Path]:
    comp: dict[str, Any] = {
        "winner": winner,
        "reasoning": f"Winner {winner}",
        "rubric": {
            "A": {
                "content_score": score_a / 2,
                "structure_score": score_a / 2,
                "overall_score": score_a,
            },
            "B": {
                "content_score": score_b / 2,
                "structure_score": score_b / 2,
                "overall_score": score_b,
            },
        },
    }
    if expectation_results is not None:
        comp["expectation_results"] = expectation_results
    if criterion_results is not None:
        comp["criterion_results"] = criterion_results
    if leak_mapping_into_comp:
        comp["mapping"] = {"A": map_a, "B": map_b}

    comp_path = _write_json(
        base_dir / f"eval-{eval_id}/comparisons/comparison-run-{run_num}.json", comp
    )
    mp_doc = {
        "eval_id": eval_id,
        "run_number": run_num,
        "mapping": {"A": map_a, "B": map_b},
        "comparator_file": f"comparisons/comparison-run-{run_num}.json",
        "blind_integrity": {
            "mapping_withheld_from_comparator": withheld,
            "leaked_config_tokens_detected": False,
        },
        "metadata": {"comparator_model": "judge-v1"},
    }
    mp_path = _write_json(
        base_dir / f"eval-{eval_id}/blind_mappings/run-{run_num}.json", mp_doc
    )
    return comp_path, mp_path


def test_comparator_all_10_adversarial_scenarios(tmp_path: Path) -> None:
    d1 = tmp_path / "rubric_only"
    cp1, _ = _write_comparator_pair(
        d1, 1, 1, "A", 9.0, 5.0, "with_skill", "without_skill"
    )
    orig_bytes = cp1.read_bytes()
    _write_comparator_pair(d1, 1, 2, "B", 4.0, 8.0, "without_skill", "with_skill")
    _write_comparator_pair(d1, 1, 3, "TIE", 6.0, 6.0, "with_skill", "without_skill")
    _write_comparator_pair(d1, 2, 1, "A", 2.0, 1.0, "with_skill", "without_skill")

    bench = generate_benchmark(d1, skill_name="comp-skill")
    _validate_against("benchmark.schema.json", bench)
    assert cp1.read_bytes() == orig_bytes, "Raw comparison.json must never be modified"
    assert bench["status"] == "COMPARABLE"
    assert bench["runs"] == [], (
        "Rubric-only comparator must NOT fabricate pass_rate runs"
    )
    bc = bench["blind_comparator"]
    assert bc["evidence_type"] == "SUBJECTIVE_BLIND_COMPARATOR"
    assert bc["wins_by_configuration"]["with_skill"] == 3
    assert bc["wins_by_configuration"]["without_skill"] == 0
    assert bc["ties"] == 1
    assert bc["paired_comparisons"] == 4
    gate = evaluate_gates(_make_good_review(), bench, _make_good_trigger())
    assert gate["status"] == "BLOCKED"
    assert gate["can_persist"] is False

    # (6) Comparator WITH structured criteria, one item NOT_MEASURED
    d6 = tmp_path / "comp_partial_criteria"
    evals_p = _write_json(d6 / "evals.json", _make_structured_evals())
    _write_comparator_pair(
        d6,
        1,
        1,
        "A",
        8.5,
        4.5,
        "with_skill",
        "without_skill",
        criterion_results={
            "A": [
                {"criterion_id": "crit-a", "status": "PASS", "evidence": "ok"},
                {"criterion_id": "crit-b", "status": "NOT_MEASURED", "evidence": ""},
            ],
            "B": [
                {"criterion_id": "crit-a", "status": "FAIL", "evidence": "no"},
                {"criterion_id": "crit-b", "status": "PASS", "evidence": "ok"},
            ],
        },
    )
    b6 = generate_benchmark(d6, evals_file=evals_p)
    assert (
        b6["criteria_analysis"]["weighted_score"]["by_configuration"]["with_skill"][
            "mean"
        ]
        is None
    )
    assert (
        b6["criteria_analysis"]["weighted_score"][
            "measurement_coverage_by_configuration"
        ]["with_skill"]
        == 0.5
    )

    # (7) Corrupted Comparator JSON
    d7 = tmp_path / "corrupt"
    cp7, mp7 = _write_comparator_pair(d7, 1, 1, "A", 8.0, 4.0)
    cp7.write_text("{corrupt json", encoding="utf-8")
    rec7, errs7 = adapt_comparator_pair(cp7, mp7)
    assert rec7 is None and any("Invalid JSON" in e for e in errs7)
    assert generate_benchmark(d7)["status"] == "INCONCLUSIVE"

    # (8) Missing blind_mapping.json
    d8 = tmp_path / "missing_map"
    _write_json(
        d8 / "eval-1/comparisons/comparison-run-1.json",
        {
            "winner": "A",
            "reasoning": "x",
            "rubric": {"A": {"overall_score": 8}, "B": {"overall_score": 4}},
        },
    )
    b8 = generate_benchmark(d8)
    assert b8["status"] == "INCONCLUSIVE"
    assert any("MISSING_BLIND_MAPPING" in n for n in b8["notes"])

    # (9) A/B mapping leaked into comparison.json
    d9 = tmp_path / "leak"
    cp9, mp9 = _write_comparator_pair(
        d9, 1, 1, "A", 8.0, 4.0, leak_mapping_into_comp=True
    )
    rec9, errs9 = adapt_comparator_pair(cp9, mp9)
    assert rec9 is None and any("BLIND_INTEGRITY_VIOLATION" in e for e in errs9)
    assert generate_benchmark(d9)["status"] == "INCONCLUSIVE"

    # (10) Duplicate keys
    d10 = tmp_path / "dupes_and_3cfg"
    _write_comparator_pair(d10, 1, 1, "A", 8.0, 4.0, "with_skill", "without_skill")
    _write_json(
        d10 / "eval-1/blind_mappings/run-1-dup.json",
        {
            "eval_id": 1,
            "run_number": 1,
            "mapping": {"A": "with_skill", "B": "without_skill"},
            "comparator_file": "comparisons/comparison-run-1-dup.json",
            "blind_integrity": {"mapping_withheld_from_comparator": True},
        },
    )
    _write_json(
        d10 / "eval-1/comparisons/comparison-run-1-dup.json",
        {
            "winner": "A",
            "reasoning": "dup",
            "rubric": {"A": {"overall_score": 8.0}, "B": {"overall_score": 4.0}},
        },
    )
    b10 = generate_benchmark(d10)
    assert b10["status"] == "INCONCLUSIVE"
    assert any("Duplicate comparator" in n for n in b10["notes"])

    # No double-counting when both Grader and Comparator exist
    d_both = tmp_path / "both_channels"
    ev_both = _write_json(d_both / "evals.json", _make_structured_evals())
    for r in (1, 2, 3):
        _write_json(
            d_both / f"eval-1/with_skill/run-{r}/grading.json",
            _make_grading("PASS", "PASS"),
        )
        _write_json(
            d_both / f"eval-1/without_skill/run-{r}/grading.json",
            _make_grading("FAIL", "FAIL"),
        )
        _write_comparator_pair(
            d_both,
            1,
            r,
            "A",
            9.0,
            4.0,
            "with_skill",
            "without_skill",
            criterion_results={
                "A": [
                    {"criterion_id": "crit-a", "status": "PASS", "evidence": "ok"},
                    {"criterion_id": "crit-b", "status": "PASS", "evidence": "ok"},
                ],
                "B": [
                    {"criterion_id": "crit-a", "status": "FAIL", "evidence": "no"},
                    {"criterion_id": "crit-b", "status": "FAIL", "evidence": "no"},
                ],
            },
        )
    b_both = generate_benchmark(d_both, evals_file=ev_both)
    assert b_both["metadata"]["run_counts_by_configuration"] == {
        "with_skill": 3,
        "without_skill": 3,
    }
    assert b_both["blind_comparator"]["paired_comparisons"] == 3
