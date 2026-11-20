import os, sys, subprocess, difflib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import script4 as S
from faster_whisper import WhisperModel
m = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
src = open('/tmp/claude-0/-home-user-JoeKiattisak/600a813c-ea4a-58bf-9347-4dc9f210e53e/scratchpad/pv/check.py').read(); ns = {}
exec(src[src.index('EN = ['):src.index('def score')], ns)
tot = []
for sc in S.SCENES:
    p = f"z/{sc[1]}.wav"
    x = np.frombuffer(subprocess.check_output(["ffmpeg","-loglevel","error","-i",p,"-f","s16le","-ac","1","-ar","16000","-"]),np.int16).astype(np.float32)/32768
    txt = "".join(s.text for s in m.transcribe(x, language="th", beam_size=5)[0])
    r = difflib.SequenceMatcher(None, ns['norm'](txt), ns['norm'](S.paragraph(sc))).ratio(); tot.append(r)
    print(f"{sc[1]:8} {r:.3f}  {txt.strip()}")
print("avg", round(sum(tot)/len(tot), 3), "min", round(min(tot), 3))
