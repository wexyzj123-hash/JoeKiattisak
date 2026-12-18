"""CBAM AIA1 Updater — local web app. Run: streamlit run app.py"""
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

from cbam_agent import engine, llm
from cbam_agent.report import LEVEL_TH, build_report, report_context

CONFIG = Path(__file__).with_name("config.local.json")

st.set_page_config(page_title="CBAM AIA1 Updater", page_icon="📊", layout="wide")


def load_cfg():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_cfg(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def workdir():
    if "workdir" not in st.session_state:
        st.session_state.workdir = tempfile.mkdtemp(prefix="cbam_")
    return st.session_state.workdir


def save_upload(f, sub):
    d = Path(workdir()) / sub
    d.mkdir(parents=True, exist_ok=True)
    p = d / Path(f.name).name
    p.write_bytes(f.getvalue())
    return str(p)


def reset_result():
    for k in ("result", "chat", "generated"):
        st.session_state.pop(k, None)


# ---------------- sidebar: settings ----------------
cfg = load_cfg()
with st.sidebar:
    st.header("⚙️ ตั้งค่า AI")
    provider = st.radio("ใช้ AI ตัวไหน", ["Claude", "Gemini"], index=0 if cfg.get("provider", "Claude") == "Claude" else 1)
    key_name = "claude_key" if provider == "Claude" else "gemini_key"
    api_key = st.text_input(f"API key ของ {provider}", value=cfg.get(key_name, ""), type="password")
    default_model = llm.CLAUDE_MODEL if provider == "Claude" else llm.GEMINI_MODEL
    model = st.text_input("ชื่อโมเดล", value=cfg.get(f"{provider}_model", default_model))
    if st.button("บันทึกการตั้งค่า"):
        cfg.update({"provider": provider, key_name: api_key, f"{provider}_model": model})
        save_cfg(cfg)
        st.success("บันทึกแล้ว (เก็บในไฟล์ config.local.json บนเครื่องนี้)")
    st.caption("AI ใช้แค่อธิบายผลการตรวจ ตัวเลขทุกตัวคำนวณโดยโปรแกรม "
               "ข้อมูลที่ส่งให้ AI คือสรุปผลการตรวจเท่านั้น ไม่ได้ส่งไฟล์ Excel ทั้งไฟล์")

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
