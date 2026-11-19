#!/usr/bin/env python3
"""envstore/run.py — เปิด Environment Store ด้วย Waitress (พอร์ต ENV_PORT ค่าเริ่มต้น 5300); อ่านค่าจาก .env ที่รากโปรเจกต์"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from shared.envfile import load_env  # noqa: E402

load_env(os.path.join(ROOT, ".env"))

from envstore.app import create_app  # noqa: E402

if __name__ == "__main__":
    from waitress import serve
    port = int(os.environ.get("ENV_PORT", "5300"))
    app = create_app()
    if os.environ.get("ENV_DISABLE_BACKGROUND") != "1":
        import threading
        import time

        def _loop():
            from envstore import db as envdb, reminders
            while True:
                try:
                    con = envdb.connect(app.config["DATABASE"])
                    try:
                        reminders.run(con)
                    finally:
                        con.close()
                except Exception as exc:  # noqa: BLE001 — งานเตือนพังต้องไม่ล้มเว็บ
                    print("reminders error:", exc)
                time.sleep(3600)
        threading.Thread(target=_loop, daemon=True, name="envstore-reminders").start()
    print(f"envstore พร้อมที่ http://0.0.0.0:{port}")
    serve(app, host="0.0.0.0", port=port)
