# ข้อมูล XD เงินปันผล (JSON)

อัปเดตอัตโนมัติวันจันทร์–ศุกร์ เวลาประมาณ 18:40 น. (เวลาไทย) จากหน้า rights-benefits ของ SETTRADE

## URL สำหรับ IT

ทุกหุ้นในรายการ:

```
https://raw.githubusercontent.com/ormbook/set-dividend-api/xd-data/xd-data/all.json
```

รายหุ้น (เปลี่ยน `ADVANC` เป็นชื่อหุ้น):

```
https://raw.githubusercontent.com/ormbook/set-dividend-api/xd-data/xd-data/ADVANC.json
```

GitHub แคชไฟล์ raw ไว้ประมาณ 5 นาที ข้อมูลใหม่อาจขึ้นช้ากว่าเวลาอัปเดตเล็กน้อย

## รูปแบบข้อมูล

```json
{
  "source": "SETTRADE rights-benefits (XD เงินปันผล)",
  "generated_at": "2026-12-01T18:40:00+07:00",
  "year_from": 2026,
  "results": [
    {
      "symbol": "PTT",
      "company": "บริษัท ปตท. จำกัด (มหาชน)",
      "status": "ok",
      "checked_at": "2026-12-01T18:40:00+07:00",
      "last_success_at": "2026-12-01T18:40:00+07:00",
      "source_url": "https://www.settrade.com/th/equities/quote/PTT/rights-benefits",
      "dividends": [
        {
          "xd_date": "2026-03-05",
          "payment_date": "2026-04-28",
          "record_date": "2026-03-06",
          "dps": "1.40",
          "currency": "THB",
          "operating_period": null,
          "dividend_source": "ปันผลจากกำไรสะสม",
          "remark": null
        }
      ],
      "note": null
    }
  ]
}
```

- วันที่เป็น ค.ศ. รูปแบบ `YYYY-MM-DD`
- `dps` เป็น string เพื่อคงทศนิยมตามที่ SET แสดง (เช่น `"0.0669"`)
- `dividends` คือทุกงวด XD เงินปันผลที่ XD date ตั้งแต่ปี `year_from` ขึ้นไป เรียงจากเก่าไปใหม่

### status

| ค่า | ความหมาย |
|---|---|
| `ok` | ตรวจสำเร็จ มีรายการ |
| `not_found` | ตรวจสำเร็จ ไม่มี XD เงินปันผลในปีนี้ |
| `stale` | รอบล่าสุดตรวจไม่สำเร็จ ข้อมูลที่แสดงมาจาก `last_success_at` |
| `error` | ตรวจไม่สำเร็จ และยังไม่เคยมีข้อมูลที่สำเร็จ |

## เพิ่ม/ลดหุ้น

แก้ไฟล์ `xd-data/symbols.txt` ใน branch `xd-data` (หนึ่งบรรทัดต่อหนึ่งหุ้น) รอบถัดไปจะเก็บให้เอง

ขั้นตอนที่ Claude ใช้เก็บข้อมูลอยู่ใน `COLLECTOR.md` ตัวแปลงข้อมูลคือ `build.py`
