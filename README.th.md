# KU Subject CLI

[English](README.md) · **ภาษาไทย**

Python CLI สำหรับค้นวิชาและอ่านข้อมูลจาก MY.KU เพื่อให้เอเจนต์ตอบคำถามจากหลายวิชาได้ในรอบเดียว

## ตัวอย่างการถาม Codex

ภาพทั้งสองจำลองการใช้งานในแชตและใช้ข้อมูลสมมติ

### 1. เช็กประกาศของวิชาที่ลงทะเบียน

![ตัวอย่างเช็กประกาศ พบสองประกาศและหนึ่งวิชาที่ไม่มีผลตรงกัน](docs/portfolio/announcements.png)

`enrollment-history` อ่านรหัสวิชาที่ลงจาก `searchEnrollResult` แล้ว `announcements` ดึงประกาศของบัญชีในเทอมนั้นครั้งเดียวผ่าน `getAnnounceStd` เพื่อกรองตามรหัสวิชา หลังติดตั้ง dependencies ลองรัน `python demo.py` เพื่อดูการกรองประกาศแบบออฟไลน์ได้

### 2. เช็กที่นั่งรายหมู่

![ตัวอย่างเช็กที่นั่ง มีผู้ลงทะเบียน 18 จาก 30 คน](docs/portfolio/seats.png)

`ku_subject.py` อ่านเวลาเรียนและจำนวนที่นั่งจาก `openSubjectForEnroll` ในตัวอย่างนี้หมู่ 1 เหลือ 12 ที่นั่ง

## วิธีเริ่มใช้งาน

ใช้ Python 3.10 ขึ้นไป ติดตั้ง dependencies ด้วย `python -m pip install -r requirements.txt` เดโมออฟไลน์ใช้ได้โดยไม่ต้องล็อกอินหรือเรียก MY.KU

หากจะดึงข้อมูลจริง ให้ใช้บัญชี KU ที่มีสิทธิ์และตั้ง `KU_APP_KEY` บนเครื่อง ติดตั้งเบราว์เซอร์ด้วย `python -m playwright install chromium` คัดลอก `config/ku-credentials.example.json` เป็น `config/ku-credentials.json` แล้วกรอกค่าบนเครื่อง เก็บข้อมูลล็อกอินและไฟล์เซสชันไว้นอก Git

```sh
python ku_subject.py --help
python ku_records.py --help
```

ดูคำสั่งสำหรับเกรด วิชาที่ต้องผ่านก่อน และประวัติลงทะเบียนเพิ่มเติมใน [คู่มือ CLI](docs/agent-runtimes/ku-records.md)
