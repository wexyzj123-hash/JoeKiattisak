"""เตรียมเสียงย่อหน้า: ตัดเงียบหัว-ท้าย · ตัดลมต่ำ (<75 Hz) · ลดเสียงหายใจช่วงเว้นวรรคแบบนุ่ม (expander) · ไม่บีบอัด
หาจุดแบ่งประโยคจากช่วงเงียบที่ใกล้ตำแหน่งคาดหมาย (ตามสัดส่วนตัวอักษร) → z/bounds.json"""
import json, os, re, subprocess, sys, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import script4 as S
os.makedirs(os.path.join(HERE, "z"), exist_ok=True)
AF = ("silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.04,areverse,"
      "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.15,areverse,"
      "highpass=f=75,agate=threshold=0.012:ratio=1.8:range=0.4:attack=8:release=220:knee=4,aresample=48000")
out = {}
for sc in S.SCENES:
    sid = sc[1]
    src = os.path.join(HERE, "z_raw", sid + ".mp3"); dst = os.path.join(HERE, "z", sid + ".wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", AF, "-ac", "1", "-c:a", "pcm_s16le", dst], check=True)
    with wave.open(dst) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    d = len(x) / sr
    # ช่วงเงียบ
    log = subprocess.run(["ffmpeg", "-i", dst, "-af", "silencedetect=noise=-36dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(v) for v in re.findall(r"silence_start: ([\d.]+)", log)]; en = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", log)]
    sil = [((a + b) / 2, b - a, b) for a, b in zip(st, en)]
    lines = sc[3]; starts = [0.0]
    if len(lines) > 1:
        tot = sum(len(l[1]) for l in lines); cum = 0
        for l in lines[:-1]:
            cum += len(l[1]); exp = d * cum / tot
            cand = [s for s in sil if s[0] > starts[-1] + 0.5]
            best = min(cand, key=lambda s: abs(s[0] - exp) - 0.6 * s[1]) if cand else (exp, 0, exp)
            starts.append(round(best[2] - 0.03, 3))      # ประโยคถัดไปเริ่มเมื่อเสียงกลับมา
    out[sid] = {"dur": round(d, 3), "starts": starts, "keys": [l[0] for l in lines]}
    print(f"{sid:8} {d:5.1f}s  starts {starts}  silences {[(round(a,2), round(b,2)) for a, b, _ in sil]}")
json.dump(out, open(os.path.join(HERE, "z", "bounds.json"), "w"), indent=1)
print("total", round(sum(v["dur"] for v in out.values()), 1), "s")
