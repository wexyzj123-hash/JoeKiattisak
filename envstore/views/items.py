"""envstore/views/items.py — ผู้ดูแลระบบแก้ไขรายการอุปกรณ์/Min/Max"""
from __future__ import annotations

import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request

from .. import deletion, items
from ..db import get_db
from ..security import permission_required

bp = Blueprint("items_admin", __name__)


@bp.route("/admin/items")
@permission_required("items.manage")
def index():
    return render_template("items_admin.html", rows=items.list_items(get_db(), include_inactive=True))


@bp.route("/admin/items", methods=["POST"])
@permission_required("items.manage")
def create():
    db = get_db()
    data, errors = items.validate_item({**request.form.to_dict(), "active": "1"}, None, db)
    if errors:
        for e in errors:
            flash(e)
    else:
        try:
            items.save_item(db, data)
            flash("เพิ่มรายการแล้ว")
        except sqlite3.IntegrityError:
            flash("รหัสรายการนี้ถูกใช้แล้ว")
    return redirect("/admin/items")


@bp.route("/admin/items/<int:item_id>", methods=["POST"])
@permission_required("items.manage")
def update(item_id):
    db = get_db()
    if db.execute("SELECT 1 FROM items WHERE id=?", (item_id,)).fetchone() is None:
        abort(404)
    data, errors = items.validate_item(request.form, item_id, db)
    if errors:
        for e in errors:
            flash(f"{request.form.get('code', '')}: {e}")
    else:
        try:
            items.save_item(db, data, item_id)
            flash("บันทึกแล้ว")
        except sqlite3.IntegrityError:
            flash("รหัสรายการนี้ถูกใช้แล้ว")
    return redirect("/admin/items")


@bp.route("/admin/items/<int:item_id>/delete", methods=["POST"])
@permission_required("items.manage")
def delete(item_id):
    action, msg = deletion.delete_item(get_db(), item_id)
    if action == "missing":
        abort(404)
    flash(msg)
    return redirect("/admin/items")
