"""End-to-end test on the company's real files. They are never committed:
set CBAM_TEST_DIR to a folder holding the master file and the 3 templates to run it."""
import glob
import os

import pytest

from cbam_agent import engine

D = os.environ.get("CBAM_TEST_DIR")
pytestmark = pytest.mark.skipif(not D, reason="CBAM_TEST_DIR not set")


def _files():
    master = glob.glob(os.path.join(D, "*CBAM*data*.xlsx"))[0]
    tpls = sorted(glob.glob(os.path.join(D, "*AIA1_CN_*.xlsx")))
    return master, [(p, os.path.basename(p)) for p in tpls]


def test_cbam_above_total_uses_cbam_as_total():
    master, tpls = _files()
    r = engine.plan(master, "CBAM data AIA1 - 2026Q2.xlsx", tpls)
    assert r.ok, [i for i in r.collector.issues if i.level == "critical"]
    washer = [c for fp in r.plans for c in fp.changes if c.item == "WASHER"]
    total = next(c.new for c in washer if c.field == "Total production (t)")
    market = next(c.new for c in washer if c.field.startswith("Produced for the market"))
    non = next(c.new for c in washer if c.field.startswith("Consumed for non-CBAM"))
    assert total == market > 0 and non == 0


def test_generates_and_verifies(tmp_path):
    master, tpls = _files()
    r = engine.plan(master, "CBAM data AIA1 - 2026Q2.xlsx", tpls)
    assert r.ok, [i for i in r.collector.issues if i.level == "critical"]
    engine.generate(r, tmp_path / "out")
    assert r.ok
    assert sorted(r.outputs) == [
        "01.AIA1_CN_73181595&73182200_Update_2026Q2.xlsx",
        "02.AIA1_CN_73182400&73182900_Update_2026Q2.xlsx",
        "03.AIA1_CN_73269098_Update_2026Q2.xlsx",
    ]
    rows = {p.row: p for p in r.master.processes}
    for fp in r.plans:
        for ch in fp.changes:
            p = rows.get(int("".join(filter(str.isdigit, ch.source.split()[0]))) if ch.source[:1].isalpha() and ch.source.split()[0][-1].isdigit() else -1)
            if p is None:
                continue
            if ch.field == "Total production (t)":
                assert ch.new == p.total
            if ch.field == "Specific electricity consumption (MWh/t)":
                assert abs(ch.new - p.see_indirect / p.supplier_ef) < 1e-15
            if ch.field == "SEE (direct) tCO2e/t":
                assert ch.new == p.see_direct


def test_totals_follow_part_rule():
    master, tpls = _files()
    r = engine.plan(master, "CBAM data AIA1 - 2026Q2.xlsx", tpls)
    by = {p.process.strip(): p for p in r.master.processes}
    assert abs(by["RING, SNAP1"].total - 5.504399) < 1e-6
    assert abs(by["WASHER"].total - by["WASHER"].cbam) < 1e-15
    assert by["BOLT1"].total == by["BOLT1"].total_master
