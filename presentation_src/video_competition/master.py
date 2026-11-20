"""มาสเตอร์เสียงพากย์: ตัดเงียบหัวท้าย · EQ ความชัด · คอมเพรสเบา · -16 LUFS · 48 kHz"""
import glob, json, os, subprocess, wave
HERE = os.path.dirname(os.path.abspath(__file__))
AF = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
      "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,"
      "highpass=f=70,equalizer=f=250:t=q:w=1.2:g=-1.5,equalizer=f=3200:t=q:w=1.4:g=2,equalizer=f=9000:t=q:w=1.5:g=1,"
      "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000")
dur = {}
for src in sorted(glob.glob(os.path.join(HERE, "el_raw", "*.mp3"))):
    k = os.path.basename(src)[:-4]
    out = os.path.join(HERE, "voice", k + ".wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", AF, "-ac", "1", "-c:a", "pcm_s16le", out], check=True)
    with wave.open(out) as w:
        dur[k] = round(w.getnframes() / w.getframerate(), 3)
json.dump(dur, open(os.path.join(HERE, "voice", "durations.json"), "w"), indent=0)
print(len(dur), "files", round(sum(dur.values()), 1), "s")
