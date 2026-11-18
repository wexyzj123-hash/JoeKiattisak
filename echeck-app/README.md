# แอป Android “E-Check” (v0.99.55)

แอปมือถือของ E-Checksheet สร้างด้วย Capacitor 8 · หน้าจอ = โหมดตรวจของระบบ (สร้างด้วย `tools/build_app_www.py`)

| ส่วน | ที่อยู่ |
|---|---|
| หน้าจอในแอป | `www/` (สร้างตอน build จาก zip ล่าสุด — ไม่เก็บใน git) |
| สะพานแอป ↔ โค้ดเดิม | `E-Checksheet/ecs/static/m/app-bridge.js` |
| ปลั๊กอินเครื่อง | `android/app/src/main/java/com/echecksheet/echeck/EcsNativePlugin.java` (อัปเดตหน้าจอ · ย้อนกลับ · เปิดเบราว์เซอร์ · หน้าต่างเว็บในแอป) |
| หน้าต่างเว็บในแอป | `android/app/src/main/java/com/echecksheet/echeck/WebActivity.java` (Dashboard · รายงาน · ดาวน์โหลด · พิมพ์) |
| ส่งผลตรวจเบื้องหลัง | `.../OutboxWorker.java` (WorkManager: ทำเมื่อมีเครือข่าย แม้ปิดแอป) |
| สร้าง APK | GitHub Actions `.github/workflows/android-app.yml` → `app-build/E-Check.apk` |

## กุญแจเซ็นแอป (สำคัญ)
กุญแจเก็บใน **GitHub › Settings › Secrets and variables › Actions** เท่านั้น (ไม่อยู่ในโค้ด):

| Secret | ค่า |
|---|---|
| `ECHECK_KEYSTORE_B64` | ไฟล์ `echeck-release.jks` แปลงเป็น base64 (ข้อความยาวบรรทัดเดียว) |
| `ECHECK_KEYSTORE_PASS` | รหัสผ่านของกุญแจ |
| `ECHECK_KEY_ALIAS` | `echeck` (ไม่ใส่ก็ได้) |
| `ECHECK_KEY_PASS` | เหมือน `ECHECK_KEYSTORE_PASS` (ไม่ใส่ก็ได้) |

- ยังไม่ตั้ง Secrets → workflow ข้ามการสร้าง APK (ไม่ล้ม) และบอกวิธีตั้งในหน้าสรุปของ Actions
- **เก็บสำรองไฟล์ .jks + รหัสผ่านไว้ที่ปลอดภัย (เช่น ตู้เซฟ/ไดรฟ์ของฝ่าย IT)** — ถ้ากุญแจหาย แอปที่ติดตั้งแล้วจะอัปเดตทับไม่ได้ ต้องถอนแล้วติดตั้งใหม่ทุกเครื่อง

## สร้างเองบนเครื่อง (ไม่จำเป็น)
```
python ../E-Checksheet/tools/build_app_www.py www
npm ci && npx cap sync android
cd android && ./gradlew assembleRelease     # ต้องมี JDK 21 + Android SDK 36
```
