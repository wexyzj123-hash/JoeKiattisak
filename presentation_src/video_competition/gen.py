"""(วิดีโอนำเสนอ v2 — คัดลอกจาก tts/gen_f5.py) เสียงพากย์แบบธรรมชาติด้วย F5-TTS-THAI (เลียนเสียงผู้พากย์จริงจากชุดข้อมูล Porjai, CC-BY-SA-4.0)
· แบ่งประโยคเป็นวรรคตามช่องว่าง (รวมวรรคสั้น ๆ เข้าด้วยกัน) → สร้างทีละวรรค → เว้นจังหวะหายใจระหว่างวรรค
· ปรับโทน: อุ่น นุ่ม (EQ ต่ำ/ลดเสียงแหลม) · บีบอัดเบา ๆ · ห้องเล็กน้อย · -16 LUFS
ใช้: python gen_f5.py <ref.wav> <ref.txt> [--only test] [--out DIR]"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lines as VL  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("ref")
ap.add_argument("reftxt")
ap.add_argument("--out", default=os.path.join(HERE, "voice"))
ap.add_argument("--test", nargs="*")
ap.add_argument("--speed", type=float, default=0.9)
ap.add_argument("--seed", type=int, default=1234)
ap.add_argument("--list")
a = ap.parse_args()

from f5_tts_th.tts import TTS  # noqa: E402

tts = TTS(model="v1")
SR = 24000
PHRASE_GAP = 0.24       # หยุดหายใจระหว่างวรรค


def phrases(text):
    """วรรคตามช่องว่าง — รวมวรรคที่สั้นกว่า ~25 ตัวอักษรเข้ากับวรรคถัดไป เพื่อไม่ให้ขาดเป็นคำ ๆ"""
    parts, buf = [], ""
    for w in text.split(" "):
        buf = (buf + " " + w).strip()
        if len(buf) >= 25:
            parts.append(buf)
            buf = ""
    if buf:
        if parts and len(buf) < 12:
            parts[-1] += " " + buf
        else:
            parts.append(buf)
    return parts


def trim(x, thr=0.012):
    e = np.convolve(np.abs(x), np.ones(240) / 240, "same")
    idx = np.where(e > thr)[0]
    if not len(idx):
        return x
    return x[max(0, idx[0] - 600): idx[-1] + 1800]


def synth(text):
    out = []
    for i, p in enumerate(phrases(text)):
        import torch
        torch.manual_seed(a.seed + i)
        w = tts.infer(ref_audio=a.ref, ref_text=open(a.reftxt, encoding="utf-8").read().strip(), gen_text=p,
                      step=24, cfg=2.0, speed=a.speed)
        w = trim(np.asarray(w, dtype=np.float32))
        if out:
            out.append(np.zeros(int(SR * PHRASE_GAP), np.float32))
        out.append(w)
    return np.concatenate(out)


def master(raw, fin):
    # อุ่นและนุ่ม: ตัดย่านต่ำมาก · เพิ่มเนื้อเสียงช่วงอก · ลดความแหลม/เสียงเสียดสี · บีบอัดเบา · ห้องเล็กน้อย · ระดับมาตรฐาน
    # เสียงสตูดิโอ: แห้ง ชัด ไม่มีเสียงห้อง — ตัดย่านต่ำ · ลดความอู้อี้ · เพิ่มความชัด · ลดเสียงเสียดสี · บีบอัด · -16 LUFS
    af = ("highpass=f=80,lowpass=f=14000,equalizer=f=170:t=q:w=1.0:g=1.5,equalizer=f=380:t=q:w=1.2:g=-2,"
          "equalizer=f=3000:t=q:w=1.2:g=2,equalizer=f=7500:t=q:w=2:g=-2,deesser=i=0.4,"
          "acompressor=threshold=-22dB:ratio=3:attack=10:release=180:makeup=2.5,loudnorm=I=-16:TP=-1.5:LRA=6,aresample=48000")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", af, "-ac", "1", fin], check=True)


os.makedirs(a.out, exist_ok=True)
lines = a.test if a.test is not None else ([l.strip() for l in open(a.list, encoding="utf-8") if l.strip()] if a.list else VL.all_lines())
dur = {}
dpath = os.path.join(a.out, "durations.json")
if a.test is None and os.path.exists(dpath):
    dur = json.load(open(dpath))
for t in lines:
    k = VL.key(t)
    fin = os.path.join(a.out, k + ".wav")
    if not os.path.exists(fin):
        raw = os.path.join(a.out, k + "_raw.wav")
        sf.write(raw, synth(t), SR)
        master(raw, fin)
        os.remove(raw)
        print("ok", f"{len(sf.read(fin)[0]) / 48000:.1f}s", t, flush=True)
    dur[k] = round(len(sf.read(fin)[0]) / 48000, 3)
json.dump(dur, open(dpath, "w"), indent=0)
print(len(dur), "lines, total", round(sum(dur.values()), 1), "s")
