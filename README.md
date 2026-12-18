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
