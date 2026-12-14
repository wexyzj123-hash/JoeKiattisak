"""สร้างไฟล์ .env พร้อมความลับแบบสุ่ม (ไม่ทับไฟล์เดิม) — ใช้โดย install.bat
ใช้: python tools/make_env.py [ที่อยู่เซิร์ฟเวอร์ เช่น localhost หรือ 192.168.1.10] [พอร์ต Hub (5000)] [พอร์ต Safety (5200)] [URL UT CMMS] [URL E-Checksheet] [พอร์ต Environment Store (5300)]"""
import os
import secrets
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, ".env")

TEMPLATE = """# สร้างอัตโนมัติโดย install.bat — ห้ามแจกจ่ายหรือ commit ไฟล์นี้ (เป็นความลับ)
SSO_SECRET={sso}
SERVICE_TOKEN={svc}
HUB_SECRET_KEY={hub}
SAFETY_SECRET_KEY={safety}
HUB_PORT={hub_port}
SAFETY_PORT={safety_port}
ENV_PORT={env_port}
ENV_SECRET_KEY={envkey}
HUB_URL=http://{host}:{hub_port}
SAFETY_URL=http://{host}:{safety_port}
ENVSTORE_URL=http://{host}:{env_port}/
SAFETY_TIMEZONE=Asia/Bangkok

# ปุ่มบน Hub เปิดระบบเดิมโดยตรง (ไม่มี SSO) — เว้นว่างได้ แก้/เพิ่มภายหลังที่ Hub > ทะเบียนระบบ
UTCMMS_URL={utcmms}
ECHECK_URL={echeck}

# นำเข้าผลตรวจจากโฟลเดอร์ที่ OneDrive ซิงก์ไฟล์คำตอบ Microsoft Forms (ไม่ต้องมี Entra app) — ใส่พาธโฟลเดอร์ แล้วเปิดระบบใหม่
#ENV_INTAKE_DIR=C:\\Users\\ชื่อผู้ใช้\\OneDrive - AISIN\\FormsResponses

# ช่องทางแจ้งเตือน (ไม่บังคับ — ใส่เฉพาะช่องทางที่ใช้ แล้วเปิดระบบใหม่)
#TELEGRAM_BOT_TOKEN=
#LINE_CHANNEL_TOKEN=
#TEAMS_WEBHOOK_URL=
#SMTP_HOST=
#SMTP_PORT=587
#SMTP_TLS=starttls
#SMTP_USER=
#SMTP_PASSWORD=
#SMTP_FROM=
"""


def main() -> int:
    if os.path.exists(PATH):
        print(".env มีอยู่แล้ว — ไม่แก้ไข")
        return 0
    host = (sys.argv[1] if len(sys.argv) > 1 else "").strip() or "localhost"
    if not all(c.isalnum() or c in ".-" for c in host):
        print("ที่อยู่เซิร์ฟเวอร์ไม่ถูกต้อง (ใช้ได้เฉพาะตัวอักษร ตัวเลข . และ -)")
        return 2
    try:
        hub_port = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].strip() else 5000
        safety_port = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].strip() else 5200
        env_port = int(sys.argv[6]) if len(sys.argv) > 6 and sys.argv[6].strip() else 5300
    except ValueError:
        print("พอร์ตต้องเป็นตัวเลข")
        return 2
    if not all(1024 <= p <= 65535 for p in (hub_port, safety_port, env_port)) or len({hub_port, safety_port, env_port}) != 3:
        print("พอร์ตต้องอยู่ระหว่าง 1024-65535 และ Hub / Safety / Environment Store ต้องไม่ซ้ำกัน")
        return 2
    links = []
    for i in (4, 5):
        raw = (sys.argv[i] if len(sys.argv) > i else "").strip()
        if raw and (not raw.lower().startswith(("http://", "https://")) or any(c in raw for c in " \t\r\n\"'")):
            print("URL ระบบเดิมต้องขึ้นต้นด้วย http:// หรือ https:// และห้ามมีช่องว่าง")
            return 2
        links.append(raw)
    with open(PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(TEMPLATE.format(sso=secrets.token_hex(32), svc=secrets.token_hex(24), hub=secrets.token_hex(32),
                                 safety=secrets.token_hex(32), host=host, hub_port=hub_port, safety_port=safety_port, env_port=env_port, envkey=secrets.token_hex(32), utcmms=links[0], echeck=links[1]))
    try:
        os.chmod(PATH, 0o600)
    except OSError:
        pass
    print(f"สร้าง .env แล้ว (ที่อยู่ {host} พอร์ต Hub {hub_port} / Safety {safety_port} / Environment Store {env_port})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
