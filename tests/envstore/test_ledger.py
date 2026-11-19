import sqlite3

import pytest

from envstore import ledger
from envstore.db import connect


@pytest.fixture
def db(app):
    con = connect(app.config["DATABASE"])
    yield con
    con.close()


def _item(db, name_prefix):
    return db.execute("SELECT * FROM items WHERE name_th LIKE ?", (name_prefix + "%",)).fetchone()


def test_receive_increases_balance(db):
    it = _item(db, "พลั่ว")
    ledger.receive(db, it["id"], 3)
    assert ledger.balance(db, it["id"]) == 3


def test_issue_decreases_balance(db):
    it = _item(db, "พลั่ว")
    ledger.receive(db, it["id"], 3)
    ledger.issue(db, it["id"], 2)
    assert ledger.balance(db, it["id"]) == 1


def test_issue_more_than_balance_raises_and_writes_nothing(db):
    it = _item(db, "พลั่ว")
    ledger.receive(db, it["id"], 3)
    n = db.execute("SELECT COUNT(*) FROM movements").fetchone()[0]
    with pytest.raises(ledger.InsufficientStock):
        ledger.issue(db, it["id"], 4)
    assert ledger.balance(db, it["id"]) == 3 and db.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == n


def test_second_issue_of_last_units_rejected(db):
    it = _item(db, "พลั่ว")
    ledger.receive(db, it["id"], 2)
    ledger.issue(db, it["id"], 2)
    with pytest.raises(ledger.InsufficientStock):
        ledger.issue(db, it["id"], 1)
    assert ledger.balance(db, it["id"]) == 0


@pytest.mark.parametrize("raw", ["", "0", "-1", "1.5", "abc", "1e9", "1000001", " ", "๑"])
def test_parse_qty_rejects_bad_values(raw):
    with pytest.raises(ValueError):
        ledger.parse_qty(raw)


def test_parse_qty_accepts_bounds():
    assert ledger.parse_qty("1") == 1 and ledger.parse_qty("1000000") == 1_000_000 and ledger.parse_qty("0", allow_zero=True) == 0


def test_movements_are_append_only(db):
    it = _item(db, "พลั่ว")
    mid = ledger.receive(db, it["id"], 1)
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("UPDATE movements SET qty=5 WHERE id=?", (mid,))
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("DELETE FROM movements WHERE id=?", (mid,))


def test_adjust_requires_reason_and_cannot_go_negative(db):
    it = _item(db, "พลั่ว")
    ledger.receive(db, it["id"], 2)
    with pytest.raises(ValueError):
        ledger.adjust(db, it["id"], -1, reason=" ")
    with pytest.raises(ValueError):
        ledger.adjust(db, it["id"], -3, reason="ชำรุด")
    ledger.adjust(db, it["id"], -1, reason="ชำรุด")
    assert ledger.balance(db, it["id"]) == 1


def test_status_labels(db):
    tube, cloth = _item(db, "สายยาง"), _item(db, "ผ้าถู")
    assert ledger.status(tube, 0) == "หมด" and ledger.status(tube, 1) == "ปกติ"
    assert [ledger.status(cloth, n) for n in (85, 100, 101)] == ["ต่ำกว่า Min", "ถึง Min", "ปกติ"]


def test_th_date_buddhist_year():
    from envstore.fmt import th_date
    assert th_date("2026-11-19") == "19 พ.ย. 2569"
