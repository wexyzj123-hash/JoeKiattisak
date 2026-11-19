"""ตรวจการออกเสียงทุกบรรทัดด้วย Whisper (faster-whisper large-v3-turbo) · บรรทัดที่ตรงน้อยกว่าเกณฑ์ → สร้างใหม่ (seed ต่างกัน) เก็บรอบที่ดีที่สุด
ใช้: python check.py [--fix] [--min 0.9]"""
import argparse, difflib, glob, json, os, shutil, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lines as L
S = os.path.dirname(HERE)
ap = argparse.ArgumentParser(); ap.add_argument("--fix", action="store_true"); ap.add_argument("--min", type=float, default=0.9); ap.add_argument("--list"); ap.add_argument("--ref", default="16913"); ap.add_argument("--voice", default=os.path.join(HERE, "voice")); ap.add_argument("--speed", default="0.88"); a = ap.parse_args()
ALL = [l.strip() for l in open(a.list, encoding="utf-8") if l.strip()] if a.list else L.all_lines()
from faster_whisper import WhisperModel
m = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
EN = [("Web Application", "เว็บแอปพลิเคชัน"), ("Web App", "เว็บแอป"), ("WebApp", "เว็บแอป"), ("Microsoft", "ไมโครซอฟต์"), ("365", "สามร้อยหกสิบห้า"), ("Excel", "เอ็กเซล"), ("Teams", "ทีมส์"), ("PDF", "พีดีเอฟ"), ("ISO", "ไอเอสโอ"), ("CAPA", "คาป้า"), ("OK", "โอเค"), ("NG", "เอ็นจี"), ("QR Code", "คิวอาร์โค้ด"), ("QR", "คิวอาร์"), ("E-Checksheet", "อีเช็คชีต"), ("E-Check Sheet", "อีเช็คชีต"), ("SCADA", "สกาดา"), ("E-Check", "อีเช็ค")]
EX = [("e-checksheet", "อีเช็คชีต"), ("e-check sheet", "อีเช็คชีต"), ("echecksheet", "อีเช็คชีต"), ("e-check", "อีเช็ค"), ("digital", "ดิจิทัล"), ("web application", "เว็บแอปพลิเคชัน"), ("web app", "เว็บแอป"), ("webapp", "เว็บแอป"), ("application", "แอปพลิเคชัน"), ("microsoft", "ไมโครซอฟต์"), ("excel", "เอ็กเซล"), ("teams", "ทีมส์"), ("pdf", "พีดีเอฟ"), ("iso", "ไอเอสโอ"), ("capa", "คาป้า"), ("scada", "สกาดา"), ("qr code", "คิวอาร์โค้ด"), ("qr", "คิวอาร์"), ("ok", "โอเค"), ("ng", "เอ็นจี"), ("server", "เซิร์ฟเวอร์"), ("realtime", "เรียลไทม์"), ("real-time", "เรียลไทม์"), ("365", "สามร้อยหกสิบห้า"), ("license", "ไลเซนส์"), ("cloud", "คลาวด์"), ("internet", "อินเทอร์เน็ต"), ("browser", "เบราว์เซอร์"), ("app", "แอป")]
NUM = [("8", "แปด"), ("4", "สี่"), ("5", "ห้า"), ("15", "สิบห้า")]
def norm(s):
    s = s.lower()
    for e, th in EX: s = s.replace(e, th)
    for e, th in EN: s = s.replace(e, th)
    for n, th in sorted(NUM, key=lambda x: -len(x[0])): s = s.replace(n, th)
    return "".join(ch for ch in s if not ch.isspace() and ch not in ".,!?“”\"'-")
def score(p, t):
    raw = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", p, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"])
    segs, _ = m.transcribe(np.frombuffer(raw, np.int16).astype(np.float32) / 32768, language="th", beam_size=5)
    txt = "".join(s.text for s in segs)
    return difflib.SequenceMatcher(None, norm(txt), norm(t)).ratio(), txt
V = a.voice; TMP = os.path.join(HERE, "fixtmp"); os.makedirs(TMP, exist_ok=True)
res = {}
for t in ALL:
    k = L.key(t); p = os.path.join(V, k + ".wav")
    sc, txt = score(p, t); res[k] = sc
    flag = "OK " if sc >= a.min else "BAD"
    print(f"{flag} {sc:.3f} | {t}\n            → {txt.strip()}", flush=True)
    if sc < a.min and a.fix:
        best = (sc, p)
        for seed in (101, 202, 303, 404):
            d = os.path.join(TMP, str(seed)); os.makedirs(d, exist_ok=True)
            for f in glob.glob(d + "/*"): os.remove(f)
            subprocess.run([os.path.join(S, "tts", "f5", "bin", "python"), os.path.join(HERE, "gen.py"), f"cand/{a.ref}.wav", f"cand/{a.ref}.txt",
                            "--out", d, "--seed", str(seed), "--speed", a.speed, "--test", t], cwd=os.path.join(S, "tts"), check=True, capture_output=True)
            q = os.path.join(d, k + ".wav"); s2, tx2 = score(q, t)
            print(f"      seed {seed} {s2:.3f} → {tx2.strip()}", flush=True)
            if s2 > best[0]:
                keep = os.path.join(TMP, f"{k}_{seed}.wav"); shutil.copy(q, keep); best = (s2, keep)
            if best[0] >= 0.97: break
        if best[1] != p: shutil.copy(best[1], p)
        res[k] = best[0]; print(f"      ใช้ {best[0]:.3f}", flush=True)
import wave
dur = {}
for t in ALL:
    with wave.open(os.path.join(V, L.key(t) + ".wav")) as w: dur[L.key(t)] = round(w.getnframes() / w.getframerate(), 3)
json.dump(dur, open(os.path.join(V, "durations.json"), "w"), indent=0)
json.dump(res, open(os.path.join(HERE, "scores.json"), "w"), indent=0)
print("ต่ำสุด", round(min(res.values()), 3), "· เฉลี่ย", round(sum(res.values()) / len(res), 3), "· รวม", round(sum(dur.values()), 1), "s")
