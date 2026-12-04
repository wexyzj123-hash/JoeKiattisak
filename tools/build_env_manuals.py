"""สร้างคู่มือ PDF ของ Environment Store จาก docs/manual/env-user.html และ env-admin.html
ใช้: python tools/build_env_manuals.py <โฟลเดอร์ภาพจาก tools/env_manual_shots.js>   → docs/manual/*.pdf (ภาพที่ตัดแล้วเก็บใน docs/manual/img-env/)"""
import os
import shutil
import subprocess
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = os.path.join(ROOT, "docs", "manual")
SIDEBAR, TOPBAR = 264, 62
FULL = {"login", "home", "inspect-phone", "slip"}                       # ไม่ตัดแถบเมนู
MAXH = {"home": 1500, "inspect-phone": 1500, "slip": 700, "inspection-detail": 1000, "cab-detail": 1100, "settings": 1250, "intake": 800, "m365": 1000,
        "cabinets-admin": 1000, "cabinet-edit": 1100, "users": 900, "items": 1000, "count": 800}


def trim_bottom(im: Image.Image) -> Image.Image:
    bg = im.getpixel((im.width - 6, im.height - 6))
    px = im.load()
    for y in range(im.height - 1, 0, -1):
        if any(px[x, y] != bg for x in range(0, im.width, 9)):
            return im.crop((0, 0, im.width, min(im.height, y + 30)))
    return im


def prep(shots: str) -> None:
    out = os.path.join(MAN, "img-env")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    for fn in sorted(os.listdir(shots)):
        if not fn.endswith(".png"):
            continue
        name = fn[:-4]
        im = Image.open(os.path.join(shots, fn)).convert("RGB")
        if name not in FULL and im.width > 800:
            im = im.crop((SIDEBAR, TOPBAR, im.width, im.height))
        im = trim_bottom(im)
        if im.height > MAXH.get(name, 1150):
            im = im.crop((0, 0, im.width, MAXH.get(name, 1150)))
        w = 1000 if im.width > 1000 else im.width
        if im.width != w:
            im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
        im.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(os.path.join(out, name + ".png"), optimize=True)


def main(shots: str) -> int:
    prep(shots)
    env = dict(os.environ)
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env["NODE_PATH"] = os.pathsep.join(p for p in (root, "/usr/lib/node_modules", "/usr/local/lib/node_modules") if p)
    for src, out, foot in (("env-user.html", "Environment-Store-คู่มือผู้ใช้.pdf", "Environment Store · คู่มือผู้ใช้งาน"),
                           ("env-admin.html", "Environment-Store-คู่มือผู้ดูแลระบบ.pdf", "Environment Store · คู่มือผู้ดูแลระบบ")):
        r = subprocess.run(["node", os.path.join(ROOT, "tools", "html2pdf.js"), os.path.join(MAN, src), os.path.join(MAN, out), foot], env=env)
        if r.returncode:
            return r.returncode
        print(out, os.path.getsize(os.path.join(MAN, out)) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
