# JoeKiattisak

## CBAM AIA1 Updater

เว็บแอปที่รันบนเครื่องตัวเอง ใช้กระจายข้อมูลจากไฟล์หลัก **CBAM data AIA1 - <ปี>Q<ไตรมาส>.xlsx**
ลงแบบฟอร์ม EU CBAM Communication Template 3 ไฟล์ พร้อมตรวจความถูกต้องและออกรายงาน

### ติดตั้งและเปิดใช้ (Windows)
1. ติดตั้ง Python 3.11 ขึ้นไปจาก https://www.python.org/downloads/ (ตอนติดตั้งติ๊ก **Add python.exe to PATH**)
2. แตกไฟล์ `CBAM_AIA1_Updater.zip` ไว้ในโฟลเดอร์ที่ต้องการ เช่น `C:\CBAM_AIA1_Updater`
3. ดับเบิลคลิก `start.bat` — ครั้งแรกจะติดตั้งเองอัตโนมัติ (ต้องต่ออินเทอร์เน็ต ใช้เวลาไม่กี่นาที)
   แล้วเปิดเบราว์เซอร์ที่ http://127.0.0.1:8501 ให้เอง (ครั้งต่อไปเปิดได้ทันที)
4. ใส่ API key ของ Claude หรือ Gemini ที่แถบซ้าย แล้วกด "บันทึกการตั้งค่า" (เก็บใน `config.local.json` บนเครื่องนี้เท่านั้น)
5. ปิดหน้าต่างสีดำเพื่อหยุดโปรแกรม ถ้าอัปเดตโปรแกรมแล้วมีปัญหา ให้ดับเบิลคลิก `update.bat`

โปรแกรมเปิดให้ใช้เฉพาะบนเครื่องนี้ (127.0.0.1) เครื่องอื่นในเครือข่ายเข้าไม่ได้

### เปิดใช้บน Windows Server ภายในบริษัท (กดครั้งเดียว)
1. แตก `CBAM_AIA1_Updater.zip` ไว้บนเซิร์ฟเวอร์ เช่น `C:\CBAM_AIA1_Updater` (ไม่ต้องติดตั้ง Python เอง)
2. ดับเบิลคลิก **`start_server.bat`** → กด Yes เพื่อให้สิทธิ์ผู้ดูแลระบบ
3. ครั้งแรกจะถาม: รหัสผ่านหน้าเว็บ (2 ครั้ง), Claude / Gemini API key (กด Enter ข้ามได้ แล้วไปตั้งในหน้าเว็บภายหลัง), พอร์ต (เสนอพอร์ตว่างให้เอง เช่น 8501 ถ้าถูกใช้อยู่จะเสนอ 8502), เปิดเองตอนรีสตาร์ต (Enter = ใช่)
4. โปรแกรมทำต่อเองทั้งหมด: ดาวน์โหลด Python ฉบับทางการ (จาก api.nuget.org) ติดตั้งไลบรารี เปิด Firewall
   ตั้งให้รันเองเมื่อเซิร์ฟเวอร์รีสตาร์ต แล้วแสดงที่อยู่ เช่น `http://SERVER01:8501` ให้ส่งต่อให้ผู้ใช้
5. ปิดหน้าต่างได้เลย โปรแกรมยังทำงานอยู่เบื้องหลัง

| ไฟล์ | ใช้ทำอะไร |
|---|---|
| `start_server.bat` | เปิดโปรแกรม (ถ้าเปิดอยู่แล้วจะแสดงที่อยู่ให้ดู) |
| `stop_server.bat` | หยุดโปรแกรม |
| `change_settings.bat` | เปลี่ยนรหัสผ่าน / API key / พอร์ต แล้วเปิดใหม่ให้ |

- ถ้าพอร์ตที่ตั้งไว้ถูกโปรแกรมอื่นใช้ (เช่นหลังรีสตาร์ต) ระบบย้ายไปพอร์ตว่างถัดไปเอง บันทึกลง `server.env` เปิด Firewall ให้ และแสดงที่อยู่ใหม่ (ดูได้จาก `start_server.bat` หรือ `logs\setup.log`)
- การตั้งค่าเก็บใน `server.env` และ API key ที่ตั้งจากหน้าเว็บเก็บใน `config.local.json` ทั้งสองไฟล์ให้สิทธิ์อ่านเฉพาะ Administrators และ SYSTEM
- log อยู่ในโฟลเดอร์ `logs\`
- ถ้าเซิร์ฟเวอร์ออกอินเทอร์เน็ตผ่าน proxy ให้ใส่ `HTTPS_PROXY=http://proxy:port` ใน `server.env` แล้วกด `start_server.bat` อีกครั้ง
- อัปเดตโปรแกรม: กด `stop_server.bat` → แตก zip ใหม่ทับ (ไม่ต้องลบ `server.env`) → กด `start_server.bat` (ติดตั้งไลบรารีใหม่ให้เองถ้ามีการเปลี่ยน)
- ใช้ HTTP ภายในเครือข่ายบริษัท ถ้าจะเปิดให้เข้าจากนอกบริษัทให้ผ่าน VPN หรือ HTTPS reverse proxy

### API key เอามาจากไหน
ใช้ตัวใดตัวหนึ่งก็พอ (AI ใช้แค่อธิบายผลการตรวจ ไม่มี key โปรแกรมก็สร้างไฟล์ได้ตามปกติ)

**Claude (Anthropic) — แนะนำ**
1. เข้า https://platform.claude.com (Claude Console — คนละบัญชีกับ claude.ai) แล้วสมัคร/ล็อกอินด้วยอีเมลบริษัท
2. เมนู **Billing** → เติมเครดิต (จ่ายตามการใช้งาน)
3. เมนู **API keys** → **Create key** → ตั้งชื่อ เช่น `CBAM server` → คัดลอก key (ขึ้นต้นด้วย `sk-ant-` จะแสดงครั้งเดียว)
4. วางในหน้าเว็บ: แถบซ้าย → **🔑 ตั้ง / เปลี่ยน API key** → วาง key → ใส่รหัสผ่านเข้าระบบเพื่อยืนยัน → **บันทึก key** (ระบบตรวจกับผู้ให้บริการก่อนบันทึก)

**Gemini (Google)**
1. เข้า https://aistudio.google.com/apikey แล้วล็อกอินบัญชี Google
2. กด **Create API key** → เลือก/สร้าง Google Cloud project → กด **Copy key** (key แบบเก่าขึ้นต้นด้วย `AIza` แบบใหม่ขึ้นต้นด้วย `AQ.` ใช้ได้ทั้งคู่)
3. ข้อควรระวัง: Gemini แบบฟรี (ไม่ผูกบัตร) Google อาจนำข้อมูลที่ส่งไปใช้ปรับปรุงบริการ — ถ้าใช้กับข้อมูลบริษัทควรเปิด billing ใน project ก่อน

Gemini ตั้งในหน้าเว็บได้แบบเดียวกัน เมื่อใส่ key แล้ว แถบซ้ายจะดึงรายชื่อโมเดลล่าสุดที่ key นั้นใช้ได้จาก API มาให้เลือกเอง (Claude ค่าเริ่มต้น `claude-opus-5-5`)

เก็บ key เป็นความลับ ถ้าหลุดให้ลบ key เดิมในหน้าเว็บผู้ให้บริการแล้วสร้างใหม่

### เปิดใช้บน Linux / Docker
1. คัดลอก `server.env.example` เป็น `server.env` แล้วตั้ง `APP_PASSWORD` และ key
2. Linux: `./start_server.sh`  หรือ Docker: `docker build -t cbam-aia1 .` แล้ว
   `docker run -d --restart unless-stopped -p 8501:8501 --env-file server.env cbam-aia1`

### ขั้นตอนใช้งานทุกไตรมาส
1. อัปโหลดไฟล์หลักของไตรมาสนี้
2. อัปโหลดไฟล์ 01/02/03 ของไตรมาสก่อน (ใช้เป็นแม่แบบ — ใช้ไฟล์ที่โปรแกรมนี้สร้างไตรมาสที่แล้วได้เลย)
3. กด **ตรวจสอบข้อมูล** → ดูปัญหาร้ายแรง / คำเตือน / รายการเซลล์ที่จะแก้
4. ถ้าไม่มีปัญหาร้ายแรง กด **สร้างไฟล์** → ดาวน์โหลด zip (3 ไฟล์ + รายงาน)
5. เปิดไฟล์ใน Excel (คำนวณสูตรใหม่อัตโนมัติ) แล้ว Save ก่อนส่ง

### ค่าที่กรอก (ต่อกระบวนการ จากตารางปันส่วนด้านขวาของไฟล์หลัก)
| แม่แบบ | ช่อง | ที่มา |
|---|---|---|
| A_InstData I9 / L9 | Reporting period | ปี+ไตรมาสจากชื่อไฟล์หลัก |
| D_Processes | Total production | ตารางซ้าย: Σ max(Total(Pcs.), CBAM(Pcs.)) × Weight(g)/pcs ÷ 10^6 ตามกระบวนการ |
| D_Processes | Produced for the market | คอลัมน์ AA |
| D_Processes | Consumed for non-CBAM goods | สูตร Total − Market (= Z − AA) |
| D_Processes | Emission factor of the electricity | ชีต Electricity ค่า weighted average |
| E_PurchPrec | Total purchase | เท่ากับ Total production |
| E_PurchPrec | Consumed in <กระบวนการของตัวเอง> | คอลัมน์ AA (กระบวนการอื่น = 0) |
| E_PurchPrec | Consumed for other purposes | สูตร Total − Consumed |
| E_PurchPrec | SEE (direct) | คอลัมน์ AD |
| E_PurchPrec | Specific electricity consumption (MWh/t) | สูตร AE ÷ AF |
| E_PurchPrec | Electricity emission factor | คอลัมน์ AF |

ช่อง Electricity consumption (MWh) ของโรงงานคงเป็น 0 ไว้ (แสดงเป็นคำเตือน)

กฎรายชิ้นส่วน: มีแค่ CBAM(Pcs.) = CBAM ทั้งหมด, เท่ากัน = 100%, Total มากกว่า = สัดส่วน CBAM ÷ Total (ระบบเตือนเมื่อผลต่างจากคอลัมน์ Z ของไฟล์หลัก)

### ปัญหาร้ายแรงที่ทำให้หยุด
ค่าติดลบในไฟล์หลัก, กระบวนการหรือ precursor ที่แม่แบบไม่มี, เซลล์เป้าหมายกลายเป็นสูตร,
ค่าไม่ใช่ตัวเลข (ให้เปิดไฟล์หลักใน Excel แล้ว Save ก่อน), ตรวจซ้ำหลังเขียนไฟล์ไม่ตรง

### หมายเหตุ
- โปรแกรมแก้ค่าในไฟล์ xlsx ตรง ๆ ทีละเซลล์ จึงคงสูตร รูปแบบ รูปภาพ และชีตซ่อนของแบบฟอร์ม EU ไว้ทั้งหมด
- AI ใช้แค่อธิบายผลเป็นภาษาไทย ไม่ได้คำนวณตัวเลข และส่งไปเฉพาะสรุปผลการตรวจ
- ห้าม commit ไฟล์ Excel ของบริษัท (`.gitignore` กันไว้แล้ว)

### ทดสอบ
```
pip install pytest
python -m pytest                      # unit tests
set CBAM_TEST_DIR=C:\path\to\files    # โฟลเดอร์ที่มีไฟล์จริง 4 ไฟล์
python -m pytest                      # รวม end-to-end
```
