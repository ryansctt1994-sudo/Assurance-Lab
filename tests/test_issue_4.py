"""Regressions for issue #4: three bounded evidence/authority gaps on main.

1. The admission receipt rho must bind the observed read-set (the module
   docstring says it does).
2. Reliance audit must judge each consumption event, so an earlier receipt for
   the same (user, dep) pair cannot hide a later unreceipted use.
3. A PASS that does not say how (mechanism) or over what (domain) it was
   established must not authorize (positive-reporting discipline, §16-17).
"""

import pytest

from assurance_lab.admission import run_admission
from assurance_lab.reliance import Receipt, RelianceLedger
from assurance_lab.verdict import Result, Verdict, authorize

STATE = {"evidence": {"ok": True}, "diagnostics": ["looked wrong"]}
PI_A = frozenset({"evidence"})


# --- 1. admission rho binds the read-set -----------------------------------------


def test_rho_differs_when_only_the_read_set_differs():
    reads_evidence = run_admission(lambda v: v["evidence"]["ok"], STATE, PI_A)
    reads_nothing = run_admission(lambda v: True, STATE, PI_A)
    assert reads_evidence.decision == reads_nothing.decision is True
    assert reads_evidence.observed_reads == ("evidence",)
    assert reads_nothing.observed_reads == ()
    assert reads_evidence.rho != reads_nothing.rho


def test_new_receipts_carry_the_read_bound_schema():
    rec = run_admission(lambda v: v["evidence"]["ok"], STATE, PI_A)
    assert rec.version == "A-v2"


def test_receipt_rho_recomputes_and_detects_a_rewritten_read_set():
    from dataclasses import replace

    from assurance_lab.admission import receipt_rho_valid

    rec = run_admission(lambda v: v["evidence"]["ok"], STATE, PI_A)
    assert receipt_rho_valid(rec)
    assert not receipt_rho_valid(replace(rec, observed_reads=()))


def test_v1_receipts_are_refused_not_silently_accepted():
    from assurance_lab.admission import receipt_rho_valid

    with pytest.raises(ValueError):
        run_admission(lambda v: True, STATE, PI_A, version="A-v1")
    rec = run_admission(lambda v: True, STATE, PI_A)
    from dataclasses import replace

    assert not receipt_rho_valid(replace(rec, version="A-v1"))


# --- 2. per-use receipts ---------------------------------------------------------


def _ledger():
    L = RelianceLedger(evidence_hash={"d": "h"}, declared={("u", "d")})
    return L, Receipt("u", "d", "h", "full", "premise", "C1", 0)


def test_earlier_receipt_does_not_mask_later_unreceipted_use():
    L, r = _ledger()
    L.record_use("u", "d", r)
    L.record_use("u", "d", None)
    assert L.audit()["missing_receipt"] == [("u", "d")]


def test_every_use_receipted_is_clean():
    L, r = _ledger()
    L.record_use("u", "d", r)
    L.record_use("u", "d", r)
    assert L.audit() == {"missing_receipt": [], "undeclared": []}


def test_unreceipted_use_before_a_receipted_one_is_still_reported():
    L, r = _ledger()
    L.record_use("u", "d", None)
    L.record_use("u", "d", r)
    assert L.audit()["missing_receipt"] == [("u", "d")]


# --- 3. PASS needs mechanism and domain -------------------------------------------


@pytest.mark.parametrize("mechanism,domain", [("", ""), ("", "3 records"),
                                              ("bfs", ""), ("  ", "3 records"),
                                              ("bfs", "\t")])
def test_pass_without_mechanism_or_domain_does_not_authorize(mechanism, domain):
    assert not authorize([Result("A", Verdict.PASS, mechanism, domain)], ["A"])


def test_one_unscoped_pass_blocks_even_beside_a_scoped_one():
    scoped = Result("A", Verdict.PASS, "bfs", "3 records")
    unscoped = Result("A", Verdict.PASS, "", "")
    assert authorize([scoped], ["A"])
    assert not authorize([scoped, unscoped], ["A"])
