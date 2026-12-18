"""CBAM AIA1 Updater — web app.

Local:  streamlit run app.py
Server: set APP_PASSWORD (and optionally ANTHROPIC_API_KEY / GEMINI_API_KEY), see README.
"""
import hmac
import io
import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

from cbam_agent import engine, llm
from cbam_agent.report import LEVEL_TH, build_report, report_context

CONFIG = Path(__file__).with_name("config.local.json")
PASSWORD = os.environ.get("APP_PASSWORD", "")
SERVER = os.environ.get("CBAM_SERVER") == "1" or bool(PASSWORD)
ENV_KEYS = {"Claude": os.environ.get("ANTHROPIC_API_KEY", ""), "Gemini": os.environ.get("GEMINI_API_KEY", "")}
WORK_ROOT = Path(os.environ.get("CBAM_WORK_DIR") or tempfile.gettempdir()) / "cbam_sessions"
KEEP_HOURS = float(os.environ.get("CBAM_KEEP_HOURS", "2"))

st.set_page_config(page_title="CBAM AIA1 Updater", page_icon="📊", layout="wide")


def require_login():
    if SERVER and not PASSWORD:
        st.error("โหมดเซิร์ฟเวอร์ต้องตั้งรหัสผ่านในตัวแปร APP_PASSWORD ก่อนเปิดใช้")
        st.stop()
    if not PASSWORD or st.session_state.get("authed"):
        return
    st.title("📊 CBAM AIA1 Updater")
    with st.form("login"):
        pw = st.text_input("รหัสผ่าน", type="password")
        ok = st.form_submit_button("เข้าสู่ระบบ", type="primary")
    if ok:
        if hmac.compare_digest(pw.encode(), PASSWORD.encode()):
            st.session_state.authed = True
            st.rerun()
        time.sleep(2)  # slow down guessing
        st.error("รหัสผ่านไม่ถูกต้อง")
    st.stop()


def cleanup_old_sessions():
    """Delete uploaded/generated files of sessions older than KEEP_HOURS."""
    if not WORK_ROOT.exists():
        return
    limit = time.time() - KEEP_HOURS * 3600
    for d in WORK_ROOT.iterdir():
        try:
            if d.is_dir() and d.stat().st_mtime < limit:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


require_login()
if "cleaned" not in st.session_state:
    cleanup_old_sessions()
    st.session_state.cleaned = True


def load_cfg():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_cfg(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def workdir():
    if "workdir" not in st.session_state:
        WORK_ROOT.mkdir(parents=True, exist_ok=True)
        st.session_state.workdir = tempfile.mkdtemp(prefix="s_", dir=WORK_ROOT)
    return st.session_state.workdir


def save_upload(f, sub):
    d = Path(workdir()) / sub
    d.mkdir(parents=True, exist_ok=True)
    p = d / Path(f.name).name
    p.write_bytes(f.getvalue())
    return str(p)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def cached_models(provider, api_key):
    return llm.list_models(provider, api_key)


def reset_result():
    for k in ("result", "chat", "generated"):
        st.session_state.pop(k, None)


# ---------------- sidebar: settings ----------------
cfg = {} if SERVER else load_cfg()
with st.sidebar:
    st.header("⚙️ ตั้งค่า AI")
    provider = st.radio("ใช้ AI ตัวไหน", ["Claude", "Gemini"], index=0 if cfg.get("provider", "Claude") == "Claude" else 1)
    key_name = "claude_key" if provider == "Claude" else "gemini_key"
    default_model = llm.CLAUDE_MODEL if provider == "Claude" else llm.GEMINI_MODEL
    if ENV_KEYS[provider]:
        api_key = ENV_KEYS[provider]
        st.success(f"ใช้ API key ของ {provider} ที่ตั้งไว้บนเซิร์ฟเวอร์")
    else:
        api_key = st.text_input(f"API key ของ {provider}", value=cfg.get(key_name, ""), type="password",
                                key=f"key_{provider}")
        st.caption("ยังไม่มี key? ดูหัวข้อ \"API key เอามาจากไหน\" ใน README")
    saved_model = cfg.get(f"{provider}_model", default_model)
    models = []
    if api_key:
        try:
            models = cached_models(provider, api_key)
        except llm.LLMError as e:
            st.caption(f"⚠️ {e}")
    if models:
        idx = models.index(saved_model) if saved_model in models else 0
        model = st.selectbox("โมเดล (ดึงรายชื่อล่าสุดจาก API)", models, index=idx, key=f"model_{provider}")
    else:
        model = st.text_input("ชื่อโมเดล", value=saved_model, key=f"model_{provider}")
    if SERVER:
        st.caption("โหมดเซิร์ฟเวอร์: key ที่พิมพ์ใช้เฉพาะรอบการใช้งานนี้ ไม่ถูกบันทึก")
    elif st.button("บันทึกการตั้งค่า"):
        cfg.update({"provider": provider, f"{provider}_model": model})
        if not ENV_KEYS[provider]:
            cfg[key_name] = api_key
        save_cfg(cfg)
        st.success("บันทึกแล้ว (เก็บในไฟล์ config.local.json บนเครื่องนี้)")
    st.caption("AI ใช้แค่อธิบายผลการตรวจ ตัวเลขทุกตัวคำนวณโดยโปรแกรม "
               "ข้อมูลที่ส่งให้ AI คือสรุปผลการตรวจเท่านั้น ไม่ได้ส่งไฟล์ Excel ทั้งไฟล์")
    if PASSWORD and st.button("ออกจากระบบ"):
        shutil.rmtree(st.session_state.get("workdir", ""), ignore_errors=True)
        st.session_state.clear()
        st.rerun()

# ---------------- main ----------------
st.title("📊 CBAM AIA1 Updater")
st.write("กระจายข้อมูลจากไฟล์หลัก **CBAM data AIA1** ลงแบบฟอร์ม CBAM Communication Template 3 ไฟล์ "
         "พร้อมตรวจความถูกต้อง")

c1, c2 = st.columns(2)
with c1:
    st.subheader("1) ไฟล์หลัก")
    master_up = st.file_uploader("CBAM data AIA1 - <ปี>Q<ไตรมาส>.xlsx", type=["xlsx"], key="master", on_change=reset_result)
with c2:
    st.subheader("2) ไฟล์แม่แบบไตรมาสก่อน (3 ไฟล์)")
    tpl_ups = st.file_uploader("01./02./03.AIA1_CN_..._Update_....xlsx", type=["xlsx"], accept_multiple_files=True,
                               key="tpls", on_change=reset_result)

ready = master_up is not None and len(tpl_ups or []) > 0
if ready and len(tpl_ups) != 3:
    st.warning(f"อัปโหลดแม่แบบมา {len(tpl_ups)} ไฟล์ (ปกติมี 3 ไฟล์) — ระบบจะตรวจว่าทุกกระบวนการในไฟล์หลักมีแม่แบบรองรับครบหรือไม่")

if st.button("🔍 3) ตรวจสอบข้อมูล", type="primary", disabled=not ready):
    reset_result()
    with st.spinner("กำลังอ่านและตรวจสอบไฟล์..."):
        mp = save_upload(master_up, "in")
        tps = [(save_upload(f, "tpl"), f.name) for f in tpl_ups]
        st.session_state.result = engine.plan(mp, master_up.name, tps)

res = st.session_state.get("result")
if res:
    issues = res.collector.issues
    n_crit = sum(i.level == "critical" for i in issues)
    n_warn = sum(i.level == "warning" for i in issues)
    st.divider()
    m = res.master
    a, b, c, d = st.columns(4)
    a.metric("ไตรมาส", m.period_label if m else "-")
    b.metric("ปัญหาร้ายแรง", n_crit)
    c.metric("คำเตือน", n_warn)
    d.metric("ช่องที่จะอัปเดต", sum(len(fp.edits) for fp in res.plans))

    if n_crit:
        st.error("พบปัญหาร้ายแรง — ยังไม่สร้างไฟล์ แก้ไฟล์หลักหรือแม่แบบตามรายการด้านล่าง แล้วอัปโหลดใหม่")
    else:
        st.success("ไม่พบปัญหาร้ายแรง สร้างไฟล์ได้")
        for fp in res.plans:
            st.write(f"• `{fp.template.filename}` → **{fp.out_name}**")

    if issues:
        df = pd.DataFrame([{"ระดับ": LEVEL_TH[i.level], "ไฟล์": i.file, "รายการ": i.item, "รายละเอียด": i.message}
                           for i in issues if i.level != "info"])
        if not df.empty:
            colors = {"ร้ายแรง": "background-color:#f8cbad", "คำเตือน": "background-color:#ffe699"}
            st.dataframe(df.style.map(lambda v: colors.get(v, ""), subset=["ระดับ"]), use_container_width=True, hide_index=True)

    with st.expander("ดูรายการเซลล์ที่จะแก้ทั้งหมด (ค่าเดิม → ค่าใหม่ และที่มา)"):
        rows = [{"ไฟล์": ch.file, "ชีต": ch.sheet, "เซลล์": ch.cell, "รายการ": ch.item, "ช่อง": ch.field,
                 "ค่าเดิม": ch.old, "ค่าใหม่": ch.new, "ที่มา": ch.source}
                for fp in res.plans for ch in fp.changes]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    if not n_crit and st.button("📝 4) สร้างไฟล์", type="primary"):
        with st.spinner("กำลังเขียนไฟล์และตรวจซ้ำ..."):
            engine.generate(res, os.path.join(workdir(), "out"))
        st.session_state.generated = True
        st.rerun()

    if st.session_state.get("generated"):
        if res.collector.has_critical:
            st.error("ตรวจซ้ำหลังเขียนไฟล์ไม่ผ่าน — ห้ามใช้ไฟล์ที่ได้ ดูรายละเอียดในรายงาน")
        else:
            for i in issues:
                if i.level == "info":
                    st.caption(f"✅ {i.file}: {i.message}")
            st.subheader("5) ดาวน์โหลด")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, path in res.outputs.items():
                    z.write(path, name)
                z.writestr(f"Report_{m.period_label}.xlsx", build_report(res))
            st.download_button("⬇️ ดาวน์โหลดทั้งหมด (.zip)", buf.getvalue(), f"CBAM_AIA1_{m.period_label}.zip",
                               "application/zip", type="primary")
            for name, path in res.outputs.items():
                st.download_button(f"⬇️ {name}", Path(path).read_bytes(), name, key=name)
            st.info("เปิดไฟล์ใน Excel แล้ว Excel จะคำนวณสูตรใหม่ทั้งหมดอัตโนมัติ ให้กด Save ก่อนส่ง")

    st.download_button("⬇️ รายงานผลการตรวจ (.xlsx)", build_report(res),
                       f"Report_{m.period_label if m else 'CBAM'}.xlsx", key="report")

    # ---------------- AI ----------------
    st.divider()
    st.subheader(f"🤖 ถาม AI ({provider})")
    chat = st.session_state.setdefault("chat", [])
    ctx = report_context(res)

    def run_ai(q):
        try:
            with st.spinner("AI กำลังอ่านรายงาน..."):
                ans = llm.ask(provider, api_key, ctx, chat, q, model)
            chat.extend([{"role": "user", "content": q}, {"role": "assistant", "content": ans}])
        except llm.LLMError as e:
            st.error(str(e))

    if not chat and st.button("สรุปผลการตรวจด้วย AI"):
        run_ai(llm.SUMMARY_PROMPT)
    for t in chat:
        with st.chat_message(t["role"]):
            st.markdown(t["content"] if t["role"] == "assistant" or t["content"] != llm.SUMMARY_PROMPT else "สรุปผลการตรวจ")
    q = st.chat_input("ถามเกี่ยวกับผลการตรวจ เช่น ทำไม WASHER ถึงติดลบ?")
    if q:
        run_ai(q)
        st.rerun()
