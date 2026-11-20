"""ตัวเชื่อม: คำบรรยายเดิมบนจอ (key ใน scenes) → คำพากย์ใหม่ (script3.DEMO) · ไม่มีฉากสไลด์ในการถ่ายทำ"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import script3 as S
_OLD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice_lines_v1.py")
if not os.path.exists(_OLD):
    _OLD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vid", "voice_lines.py")
_ns = {}
exec(open(_OLD, encoding="utf-8").read(), _ns)
_old = list(_ns["SAY"].keys())
_order = [f"p{i}" for i in range(1, 11)] + [f"d{i}" for i in range(1, 6)] + [f"a{i}" for i in range(1, 7)]
SAY = {h: S.DEMO[k][0] for h, k in zip(_old[:21], _order)}
for i in range(1, 9):
    SAY["@r%d" % i] = S.DEMO["r%d" % i][0]
SLIDE_SAY = {}
key = S.key
