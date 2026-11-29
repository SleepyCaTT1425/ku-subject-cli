# KU Subject CLI

[English](README.md) · **ภาษาไทย**

Python CLI สำหรับค้นวิชาและอ่านข้อมูลจาก MY.KU เพื่อให้เอเจนต์ตอบคำถามจากหลายวิชาได้ในรอบเดียว

## ตัวอย่างการถาม Codex

ภาพแคปจากแชต Codex ที่ใช้ KU Subject CLI จริง ผลในภาพเป็นข้อมูล MY.KU ณ เวลาที่แคป

### 1. เช็กประกาศประจำเทอม

![Codex สรุปประกาศ MY.KU สามรายการของเทอม 2569/2](docs/portfolio/announcements.png)

`ku_records.py announcements` ดึงประกาศที่บัญชีเห็นในเทอมที่ขอผ่าน `getAnnounceStd` ภาพนี้แสดงผลสรุปประกาศ Google Classroom สามรายการ

### 2. เช็กสถานะรายวิชาและการลงทะเบียน

![Codex สรุปหน่วยกิตที่ลง หมู่เรียน ที่นั่ง และประกาศรายวิชา](docs/portfolio/seats.png)

Codex รวมผลจาก `enrollment-history` (`searchEnrollResult`) การค้นหมู่เรียน (`openSubjectForEnroll`) และฟีดประกาศ ภาพแสดงยอดลงทะเบียนและแถวต้น ๆ ของตารางรายวิชา

## วิธีเริ่มใช้งาน

ใช้ Python 3.10 ขึ้นไป ติดตั้ง dependencies ด้วย `python -m pip install -r requirements.txt` เดโมออฟไลน์ใช้ได้โดยไม่ต้องล็อกอินหรือเรียก MY.KU

หากจะดึงข้อมูลจริง ให้ใช้บัญชี KU ที่มีสิทธิ์และตั้ง `KU_APP_KEY` บนเครื่อง ติดตั้งเบราว์เซอร์ด้วย `python -m playwright install chromium` คัดลอก `config/ku-credentials.example.json` เป็น `config/ku-credentials.json` แล้วกรอกค่าบนเครื่อง เก็บข้อมูลล็อกอินและไฟล์เซสชันไว้นอก Git

```sh
python ku_subject.py --help
python ku_records.py --help
```

ดูคำสั่งสำหรับเกรด วิชาที่ต้องผ่านก่อน และประวัติลงทะเบียนเพิ่มเติมใน [คู่มือ CLI](docs/agent-runtimes/ku-records.md)
