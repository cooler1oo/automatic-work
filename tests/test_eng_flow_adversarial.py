#!/usr/bin/env python3
"""Independent Adversarial Acceptance Tests adapted for eng-flow monorepo.

Covers:
  A. Candidate / Baseline role resolution (including Windows NTFS case-insensitivity safe ROLE_CONFLICT contract)
  B. Blind Comparator integrity (custom token leaks, all-field scanning, SHA-256 verification, anti-forgery)
  C. Quality Gates fail-closed behavior (missing/corrupt/contradictory evidence, Bucket D, resource overhead)
  D. Manifest & reproducible test dependency consistency
  E. Red-team self-review regressions
  F. Critical regression & weighted uplift consistency regressions
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_ENG_SCRIPTS = REPO_ROOT / "modules/skill-engineering/scripts"

if str(SKILL_ENG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_ENG_SCRIPTS))

from adapt_comparator import (  # type: ignore[import-not-found]  # noqa: E402
    adapt_comparator_pair,
    verify_canonical_record,
)
from aggregate_benchmark import (  # type: ignore[import-not-found]  # noqa: E402
    _resolve_config_roles,
    generate_benchmark,
    generate_markdown,
)
from evaluate_quality_gates import (  # type: ignore[import-not-found]  # noqa: E402
    evaluate_gates,
)


def _write_json(path: Path, obj: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _evals_fixture(skill_name: str = "demo-skill") -> dict[str, Any]:
    return {
        "skill_name": skill_name,
        "evals": [
            {
                "id": 1,
                "prompt": "Solve task with verifiable output",
                "criteria": [
                    {
                        "id": "crit-core",
                        "description": "Core check",
                        "weight": 2.0,
                        "core": True,
                        "critical": True,
                    },
                    {
                        "id": "crit-extra",
                        "description": "Extra check",
                        "weight": 1.0,
                        "core": False,
                        "critical": False,
                    },
                ],
            }
        ],
    }


def _grading_fixture(
    core_status: str,
    extra_status: str,
    *,
    duration: float | None = 12.0,
    tool_calls: int | None = 3,
    output_chars: int | None = 420,
    tokens: int | None = None,
    configuration: str | None = None,
) -> dict[str, Any]:
    metrics: dict[str, Any] = {"errors_encountered": 0}
    if tool_calls is not None:
        metrics["total_tool_calls"] = tool_calls
    if output_chars is not None:
        metrics["output_chars"] = output_chars
    if tokens is not None:
        metrics["total_tokens"] = tokens
    doc: dict[str, Any] = {
        "criterion_results": [
            {
                "criterion_id": "crit-core",
                "status": core_status,
                "evidence": f"core={core_status}",
            },
            {
                "criterion_id": "crit-extra",
                "status": extra_status,
                "evidence": f"extra={extra_status}",
            },
        ],
        "execution_metrics": metrics,
        "timing": {"total_duration_seconds": duration} if duration is not None else {},
    }
    if configuration is not None:
        doc["configuration"] = configuration
    return doc


def _good_review(skill_name: str = "demo-skill") -> dict[str, Any]:
    return {
        "skill_name": skill_name,
        "overall_score": 92.0,
        "critical_errors": 0,
        "gate_pass": True,
    }


def _good_trigger() -> dict[str, Any]:
    return {"tp": 10, "fn": 0, "tn": 10, "fp": 0}


def _build_pair_workspace(
    root: Path,
    cfg_a: str,
    cfg_b: str,
    a_statuses: tuple[str, str],
    b_statuses: tuple[str, str],
    *,
    repeats: int = 3,
    skill_name: str = "demo-skill",
    run_meta: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    evals_p = _write_json(root / "evals.json", _evals_fixture(skill_name))
    for r in range(1, repeats + 1):
        _write_json(
            root / f"eval-1/{cfg_a}/run-{r}/grading.json",
            _grading_fixture(*a_statuses),
        )
        _write_json(
            root / f"eval-1/{cfg_b}/run-{r}/grading.json",
            _grading_fixture(*b_statuses),
        )
    if run_meta is not None:
        _write_json(root / "run_metadata.json", run_meta)
    return root, evals_p


# =====================================================================
# A. Candidate / Baseline Role Identification Adversarial Suite
# =====================================================================


def test_role_repro_failing_custom_candidate_vs_passing_baseline_never_passes(
    tmp_path: Path,
) -> None:
    ws, ep = _build_pair_workspace(
        tmp_path / "r2_repro",
        "skill-v2",
        "baseline",
        ("FAIL", "FAIL"),
        ("PASS", "PASS"),
        skill_name="failing-skill",
    )

    bench_auto = generate_benchmark(ws, skill_name="failing-skill", evals_file=ep)
    assert bench_auto["status"] == "INCONCLUSIVE"
    assert bench_auto["comparison"]["role_resolution"]["status"] == "AMBIGUOUS"
    assert bench_auto["comparison"]["candidate_config"] is None
    assert bench_auto["criteria_analysis"]["weighted_score"]["paired_delta"] is None
    gate_auto = evaluate_gates(
        _good_review("failing-skill"), bench_auto, _good_trigger()
    )
    assert gate_auto["status"] == "BLOCKED"
    assert gate_auto["can_persist"] is False

    bench_exp = generate_benchmark(
        ws,
        skill_name="failing-skill",
        evals_file=ep,
        candidate_config="skill-v2",
        baseline_config="baseline",
    )
    assert bench_exp["status"] == "COMPARABLE"
    assert bench_exp["comparison"]["candidate_config"] == "skill-v2"
    assert bench_exp["comparison"]["baseline_config"] == "baseline"
    assert bench_exp["comparison"]["role_resolution"]["source"] == "cli_explicit"
    assert bench_exp["criteria_analysis"]["weighted_score"]["paired_delta"] == -1.0
    gate_exp = evaluate_gates(_good_review("failing-skill"), bench_exp, _good_trigger())
    assert gate_exp["status"] == "FAIL"
    assert gate_exp["can_persist"] is False
    assert "weighted_uplift" in gate_exp["failed_gates"]
    assert "core_acceptance" in gate_exp["failed_gates"]
    assert "critical_regression" in gate_exp["failed_gates"]
    assert "bucket_d" in gate_exp["failed_gates"]


@pytest.mark.parametrize(
    "cand,base",
    [
        ("with_skill", "without_skill"),
        ("candidate", "baseline"),
        ("new_skill", "old_skill"),
        ("With_Skill", "WITHOUT_SKILL"),
        ("Candidate", "Baseline"),
    ],
)
def test_role_standard_pairs_and_case_variants_auto_resolve(
    tmp_path: Path, cand: str, base: str
) -> None:
    ws, ep = _build_pair_workspace(
        tmp_path / f"{cand}_{base}",
        cand,
        base,
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    bench = generate_benchmark(ws, skill_name="demo-skill", evals_file=ep)
    assert bench["status"] == "COMPARABLE"
    assert bench["comparison"]["candidate_config"] == cand
    assert bench["comparison"]["baseline_config"] == base
    assert bench["comparison"]["role_resolution"]["status"] == "RESOLVED"
    assert bench["comparison"]["role_resolution"]["source"] == "standard_pair_auto"
    assert bench["criteria_analysis"]["weighted_score"]["paired_delta"] == 1.0
    md = generate_markdown(bench)
    assert f"| Metric | {cand} | {base} | Delta ({cand} - {base}) |" in md


@pytest.mark.parametrize(
    "cfg_a,cfg_b",
    [
        ("alpha-base", "zeta-cand"),
        ("z-cand", "a-base"),
        ("with_skill", "custom-base"),
        ("custom-cand", "without_skill"),
        ("with_skill", "candidate"),
        ("baseline", "without_skill"),
    ],
)
def test_role_ambiguous_or_duplicate_aliases_refuse_auto_guess(
    tmp_path: Path, cfg_a: str, cfg_b: str
) -> None:
    ws, ep = _build_pair_workspace(
        tmp_path / f"ambig_{cfg_a}_{cfg_b}",
        cfg_a,
        cfg_b,
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    bench = generate_benchmark(ws, skill_name="demo-skill", evals_file=ep)
    assert bench["status"] == "INCONCLUSIVE"
    assert bench["comparison"]["role_resolution"]["status"] == "AMBIGUOUS"
    assert any("AMBIGUOUS_CONFIG_ROLES" in n for n in bench["notes"])
    gate = evaluate_gates(_good_review(), bench, _good_trigger())
    assert gate["status"] == "BLOCKED" and gate["can_persist"] is False


def test_role_metadata_resolution_conflicts_and_three_configs(tmp_path: Path) -> None:
    # 1. run_metadata.json resolves custom names cleanly
    ws1, ep1 = _build_pair_workspace(
        tmp_path / "meta_ok",
        "z-candidate-v2",
        "a-baseline-v1",
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
        run_meta={
            "candidate_config": "z-candidate-v2",
            "baseline_config": "a-baseline-v1",
        },
    )
    b1 = generate_benchmark(ws1, skill_name="demo-skill", evals_file=ep1)
    assert b1["status"] == "COMPARABLE"
    assert b1["comparison"]["role_resolution"]["source"] == "run_metadata"
    assert b1["comparison"]["candidate_config"] == "z-candidate-v2"
    assert b1["criteria_analysis"]["weighted_score"]["paired_delta"] == 1.0
    assert evaluate_gates(_good_review(), b1, _good_trigger())["status"] == "PASS"

    # 2. configuration_roles with duplicate candidate role -> ROLE_CONFLICT
    ws2, ep2 = _build_pair_workspace(
        tmp_path / "meta_dup_role",
        "c1",
        "c2",
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
        run_meta={"configuration_roles": {"c1": "candidate", "c2": "candidate"}},
    )
    b2 = generate_benchmark(ws2, skill_name="demo-skill", evals_file=ep2)
    assert b2["status"] == "INCONCLUSIVE"
    assert b2["comparison"]["role_resolution"]["status"] == "CONFLICT"

    # 3. CLI conflicts with run_metadata.json -> ROLE_CONFLICT
    b3 = generate_benchmark(
        ws1,
        skill_name="demo-skill",
        evals_file=ep1,
        candidate_config="a-baseline-v1",
        baseline_config="z-candidate-v2",
    )
    assert b3["status"] == "INCONCLUSIVE"
    assert b3["comparison"]["role_resolution"]["status"] == "CONFLICT"

    # 4. Metadata references nonexistent directory -> CONFIG_IDENTITY_MISMATCH
    ws4, ep4 = _build_pair_workspace(
        tmp_path / "meta_mismatch",
        "real-cand",
        "real-base",
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
        run_meta={"candidate_config": "ghost-cand", "baseline_config": "real-base"},
    )
    b4 = generate_benchmark(ws4, skill_name="demo-skill", evals_file=ep4)
    assert b4["status"] == "INCONCLUSIVE"
    assert any("CONFIG_IDENTITY_MISMATCH" in n for n in b4["notes"])

    # 5. grading.json internal 'configuration' disagrees with directory name
    ws5, ep5 = _build_pair_workspace(
        tmp_path / "dir_mismatch",
        "with_skill",
        "without_skill",
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    _write_json(
        ws5 / "eval-1/with_skill/run-1/grading.json",
        _grading_fixture("PASS", "PASS", configuration="without_skill"),
    )
    b5 = generate_benchmark(ws5, skill_name="demo-skill", evals_file=ep5)
    assert b5["status"] == "INCONCLUSIVE"
    assert any("CONFIG_IDENTITY_MISMATCH" in n for n in b5["notes"])

    # 6. >2 configurations without explicit selection -> AMBIGUOUS; with explicit -> COMPARABLE
    ws6, ep6 = _build_pair_workspace(
        tmp_path / "three_cfg",
        "with_skill",
        "without_skill",
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    for r in (1, 2, 3):
        _write_json(
            ws6 / f"eval-1/ablation-v3/run-{r}/grading.json",
            _grading_fixture("PASS", "FAIL"),
        )
    b6_auto = generate_benchmark(ws6, skill_name="demo-skill", evals_file=ep6)
    assert b6_auto["status"] == "INCONCLUSIVE"
    b6_exp = generate_benchmark(
        ws6,
        skill_name="demo-skill",
        evals_file=ep6,
        candidate_config="with_skill",
        baseline_config="without_skill",
    )
    assert b6_exp["status"] == "COMPARABLE"

    # 7. Case-colliding configuration names ('With_Skill' vs 'with_skill') -> ROLE_CONFLICT
    # Probe filesystem case sensitivity so Windows NTFS verifies the exact ROLE_CONFLICT
    # contract via the role resolver & metadata fixtures rather than colliding directories.
    probe = tmp_path / "case_probe"
    (probe / "With_Skill").mkdir(parents=True)
    fs_case_sensitive = not (probe / "with_skill").exists()

    if fs_case_sensitive:
        ws7, ep7 = _build_pair_workspace(
            tmp_path / "case_collide",
            "With_Skill",
            "with_skill",
            ("PASS", "PASS"),
            ("FAIL", "FAIL"),
        )
        b7 = generate_benchmark(ws7, skill_name="demo-skill", evals_file=ep7)
        assert b7["status"] == "INCONCLUSIVE"
        assert b7["comparison"]["role_resolution"]["status"] == "CONFLICT"
        assert any("ROLE_CONFLICT" in n for n in b7["notes"])
    else:
        cand, base, role_res, err = _resolve_config_roles(
            ["With_Skill", "with_skill"], None, None
        )
        assert cand is None and base is None
        assert role_res["status"] == "CONFLICT"
        assert err is not None and "ROLE_CONFLICT" in err
        assert "case-colliding" in err

        # Also verify metadata fixture with colliding/conflicting roles produces INCONCLUSIVE/CONFLICT
        ws7_ntfs, ep7_ntfs = _build_pair_workspace(
            tmp_path / "case_collide_ntfs",
            "With_Skill",
            "without_skill",
            ("PASS", "PASS"),
            ("FAIL", "FAIL"),
            run_meta={
                "candidate_config": "With_Skill",
                "baseline_config": "without_skill",
                "configuration_roles": {
                    "with_skill": "candidate",
                    "without_skill": "baseline",
                },
            },
        )
        b7_ntfs = generate_benchmark(
            ws7_ntfs, skill_name="demo-skill", evals_file=ep7_ntfs
        )
        assert b7_ntfs["status"] == "INCONCLUSIVE"
        assert b7_ntfs["comparison"]["role_resolution"]["status"] == "CONFLICT"
        assert any("ROLE_CONFLICT" in n for n in b7_ntfs["notes"])


# =====================================================================
# B. Blind Comparator Integrity Adversarial Suite
# =====================================================================


def _make_clean_comp_pair(
    base_dir: Path,
    eval_id: int = 1,
    run_num: int = 1,
    map_a: str = "candidate-release-2026",
    map_b: str = "baseline-stable",
    *,
    comp_overrides: dict[str, Any] | None = None,
    map_overrides: dict[str, Any] | None = None,
    pin_sha: bool = False,
) -> tuple[Path, Path]:
    comp: dict[str, Any] = {
        "winner": "A",
        "reasoning": "Output A is more accurate and complete than Output B.",
        "rubric": {
            "A": {"content_score": 4.5, "structure_score": 4.5, "overall_score": 9.0},
            "B": {"content_score": 2.5, "structure_score": 2.5, "overall_score": 5.0},
        },
    }
    if comp_overrides:
        comp.update(comp_overrides)
    cp = _write_json(
        base_dir / f"eval-{eval_id}/comparisons/comparison-run-{run_num}.json", comp
    )
    mp_doc: dict[str, Any] = {
        "eval_id": eval_id,
        "run_number": run_num,
        "mapping": {"A": map_a, "B": map_b},
        "comparator_file": f"comparisons/comparison-run-{run_num}.json",
        "blind_integrity": {
            "mapping_withheld_from_comparator": True,
            "leaked_config_tokens_detected": False,
        },
        "metadata": {"comparator_model": "judge-v1"},
    }
    if pin_sha:
        mp_doc["comparison_sha256"] = _sha256(cp)
    if map_overrides:
        mp_doc.update(map_overrides)
    mp = _write_json(
        base_dir / f"eval-{eval_id}/blind_mappings/run-{run_num}.json", mp_doc
    )
    return cp, mp


def test_comparator_custom_config_leaks_detected_across_all_surfaces(
    tmp_path: Path,
) -> None:
    cp_ok, mp_ok = _make_clean_comp_pair(tmp_path / "clean")
    rec_ok, errs_ok = adapt_comparator_pair(cp_ok, mp_ok)
    assert errs_ok == [] and rec_ok is not None
    assert rec_ok["integrity_proof"]["comparison_sha256"] == _sha256(cp_ok)
    assert rec_ok["integrity_proof"]["mapping_sha256"] == _sha256(mp_ok)

    # 1. Leak custom config names in inputs/paths
    cp1, mp1 = _make_clean_comp_pair(
        tmp_path / "leak_inputs",
        comp_overrides={
            "inputs": {
                "A_file": "/eval-1/candidate-release-2026/run-1/out.md",
                "B_file": "/eval-1/baseline-stable/run-1/out.md",
            }
        },
    )
    rec1, errs1 = adapt_comparator_pair(cp1, mp1)
    assert rec1 is None and any(
        "BLIND_INTEGRITY_VIOLATION" in e and "candidate-release-2026" in e
        for e in errs1
    )

    # 2. Leak custom config name in reasoning prose
    cp2, mp2 = _make_clean_comp_pair(
        tmp_path / "leak_reasoning",
        comp_overrides={
            "reasoning": "Clearly candidate-release-2026 outperformed the other response."
        },
    )
    rec2, errs2 = adapt_comparator_pair(cp2, mp2)
    assert rec2 is None and any("BLIND_INTEGRITY_VIOLATION" in e for e in errs2)

    # 3. Leak custom config name in logs / context
    cp3, mp3 = _make_clean_comp_pair(
        tmp_path / "leak_logs",
        comp_overrides={
            "logs": ["Loaded artifact from baseline-stable"],
            "context": {"env": "prod"},
        },
    )
    rec3, errs3 = adapt_comparator_pair(cp3, mp3)
    assert rec3 is None and any("BLIND_INTEGRITY_VIOLATION" in e for e in errs3)

    # 4. Leak standard config token ('with_skill')
    cp4, mp4 = _make_clean_comp_pair(
        tmp_path / "leak_std",
        comp_overrides={"reasoning": "Output A appears to be the with_skill version."},
    )
    rec4, errs4 = adapt_comparator_pair(cp4, mp4)
    assert rec4 is None and any("with_skill" in e for e in errs4)

    # 5. Comparator accessed blind_mapping file
    cp5, mp5 = _make_clean_comp_pair(
        tmp_path / "leak_mapping_ref",
        comp_overrides={"logs": ["Read blind_mappings/run-1.json before judging"]},
    )
    rec5, errs5 = adapt_comparator_pair(cp5, mp5)
    assert rec5 is None and any("BLIND_INTEGRITY_VIOLATION" in e for e in errs5)

    # 6. Incomplete pair: criterion_results has only A, missing B
    cp6, mp6 = _make_clean_comp_pair(
        tmp_path / "incomplete_pair",
        comp_overrides={
            "criterion_results": {
                "A": [{"criterion_id": "crit-core", "status": "PASS", "evidence": "ok"}]
            }
        },
    )
    rec6, errs6 = adapt_comparator_pair(cp6, mp6)
    assert rec6 is None and any("INCOMPLETE_PAIR" in e for e in errs6)


def test_comparator_tampering_forgery_and_mapping_swap_rejected(
    tmp_path: Path,
) -> None:
    # 1. Raw comparison modified after blind_mapping pinned comparison_sha256
    d1 = tmp_path / "raw_tamper"
    cp1, mp1 = _make_clean_comp_pair(
        d1, map_a="with_skill", map_b="without_skill", pin_sha=True
    )
    raw = json.loads(cp1.read_text(encoding="utf-8"))
    raw["winner"] = "B"
    cp1.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    rec1, errs1 = adapt_comparator_pair(cp1, mp1)
    assert rec1 is None and any("SHA-256 mismatch" in e for e in errs1)

    # 2. Forged canonical record with no real sources -> REJECTED
    d2 = tmp_path / "forged_no_src"
    _write_json(
        d2 / "canonical_records/fake.json",
        {
            "record_type": "comparator_pair",
            "evidence_source": "blind_comparator_subjective_only",
            "eval_id": 1,
            "run_number": 1,
            "source_file": "/nonexistent/comparison.json",
            "blind_integrity_valid": True,
            "mapping": {"A": "with_skill", "B": "without_skill"},
            "winner_label": "A",
            "winner_configuration": "with_skill",
            "rubric_scores": {"with_skill": 9.5, "without_skill": 2.0},
            "configurations": {
                "with_skill": {"rubric": {"overall_score": 9.5}},
                "without_skill": {"rubric": {"overall_score": 2.0}},
            },
        },
    )
    b2 = generate_benchmark(d2, skill_name="forged")
    assert b2["status"] == "INCONCLUSIVE"
    assert b2["blind_comparator"] is None
    assert any("UNVERIFIABLE_CANONICAL_RECORD" in n for n in b2["notes"])

    # 3. Real canonical record tampered -> REJECTED
    d3 = tmp_path / "tampered_canonical"
    cp3, mp3 = _make_clean_comp_pair(d3, map_a="with_skill", map_b="without_skill")
    rec3, errs3 = adapt_comparator_pair(cp3, mp3)
    assert errs3 == [] and rec3 is not None
    rec3["winner_configuration"] = "without_skill"
    _write_json(d3 / "canonical_records/eval-1-run-1.json", rec3)
    b3 = generate_benchmark(d3, skill_name="tampered")
    assert b3["status"] == "INCONCLUSIVE"
    assert any("CANONICAL_RECORD_TAMPERED" in n for n in b3["notes"])

    # 4. Real canonical record generated, then blind_mapping.json swapped -> REJECTED
    d4 = tmp_path / "swapped_mapping"
    cp4, mp4 = _make_clean_comp_pair(d4, map_a="with_skill", map_b="without_skill")
    rec4, errs4 = adapt_comparator_pair(cp4, mp4)
    assert errs4 == [] and rec4 is not None
    _write_json(d4 / "canonical_records/eval-1-run-1.json", rec4)
    swapped = json.loads(mp4.read_text(encoding="utf-8"))
    swapped["mapping"] = {"A": "without_skill", "B": "with_skill"}
    mp4.write_text(json.dumps(swapped, indent=2), encoding="utf-8")
    ver4, verrs4 = verify_canonical_record(
        rec4, record_path=d4 / "canonical_records/eval-1-run-1.json", base_dir=d4
    )
    assert ver4 is None and any("SHA-256" in e for e in verrs4)
    b4 = generate_benchmark(d4, skill_name="swapped")
    assert b4["status"] == "INCONCLUSIVE"
