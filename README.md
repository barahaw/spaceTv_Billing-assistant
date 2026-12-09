# Space TV Billing Assistant — مساعد توثيق وفواتير سبيس تڤ

تطبيق سطح مكتب Windows يعمل **بدون إنترنت** لتسجيل اشتراكات سبيس تڤ الاستثنائية
وإصدار **مستندات PDF احترافية بمقاس A4** باللغة العربية، مع أرشيف، تقارير مالية،
نسخ احتياطي، ومولّد رسائل واتساب.

An offline Windows desktop app (PySide6 + SQLite + ReportLab) for registering
exceptional Space TV subscriptions and generating professional Arabic A4 PDFs.

---

## القواعد التجارية / Business rules

| المدة | السعر الثابت |
|------|--------------|
| 6 شهور | 50 شيكلاً |
| سنة (12 شهراً) | 90 شيكلاً |

- السعر **مشتق تلقائياً** من المدة ولا يُعدَّل يدوياً.
- «الشخص الطالب» و«الحساب المسجّل عليه / الموزّع» حقلان منفصلان ولا يُدمجان.
- قيمة التسجيل = **قيمة موثّقة غير محصّلة** (تُعرض بهذا الوصف في كل التقارير).
- **لا** يتم اختلاق أي بيانات شركة؛ حقول الترويسة تُضبط من الإعدادات.

## الميزات / Features

- لوحة تحكم (عدد الاشتراكات، القيمة الموثّقة، إحصاءات 6 شهور / سنة).
- نموذج تسجيل يعرض السعر تلقائياً + تحذير من التكرار.
- إصدار مستند PDF عربي RTL (Amiri) مع دعم رمز الشيكل `₪`.
- أرشيف اشتراكات بالبحث والتصفية والتصدير.
- إدارة الموزّعين.
- تقارير مالية + تصدير CSV وExcel (RTL) وPDF.
- مولّد رسائل واتساب (نسخ فقط — لا إرسال تلقائي).
- إدخال ذكي بالعربية (تحليل رسالة لاستخراج الاسم/المدة/الموزّع/الطالب).
- إعدادات (بيانات الشركة، مخرجات، نسخ احتياطي، مظهر فاتح/داكن).
- نسخ احتياطي تلقائي يومي + استعادة.
- سجلّ أخطاء إلى ملف.

## المتطلبات / Requirements

- Windows 10/11
- Python 3.12 أو أحدث (تم التطوير على 3.13)

## التشغيل للتطوير / Run (development)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.main
```

في Windows قد تحتاج لضبط الترميز عند الطباعة:

```powershell
$env:PYTHONIOENCODING = "utf-8"
```

## البيانات / Where data lives

- أثناء التطوير: `./data/` داخل المشروع
  (`database/`, `documents/`, `backups/`, `exports/`, `logs/`).
- في النسخة المثبّتة (`exe`): `%APPDATA%\SpaceTVBillingAssistant\`.
- قاعدة البيانات والملفات **خارج** ملف التنفيذ حتى لا تُفقد عند الترقية.

## الاختبارات / Tests

```powershell
pip install -r requirements-dev.txt
pytest
```

يغطي: التسعير، التسجيل، فصل الطالب عن الموزّع، ترقيم المستندات، إنتاج PDF بمقاس A4،
التقارير والتصدير، التحليل اللغوي، والنسخ الاحتياطي/الاستعادة.

## بناء ملف تنفيذي / Build the executable

```powershell
pip install -r requirements-dev.txt
python scripts/build.py
```

الناتج:

```
dist\SpaceTVBillingAssistant\SpaceTVBillingAssistant.exe
```

الخطوط والأيقونات تُضمَّن تلقائياً من `app/resources`.

للتحقق من أن النسخة المبنية تُنتج مستنداً صحيحاً دون فتح الواجهة:

```powershell
dist\SpaceTVBillingAssistant\SpaceTVBillingAssistant.exe --selftest selftest.pdf
```

## هيكل المشروع / Project structure

```
app/
  main.py                نقطة الدخول
  core/                  config, database, pricing
  models/                SQLAlchemy models
  services/              التسجيل، التسعير، PDF، التقارير، التحليل، النسخ الاحتياطي...
  ui/                    النوافذ والمكوّنات والثيمات
  resources/             الخطوط والأيقونات
  utils/                 العربية والتسجيل (logging)
scripts/
  entry.py               مدخل PyInstaller
  build.py               سكربت البناء
tests/                   اختبارات pytest
```

## ملاحظات / Notes

- التطبيق لا يستخدم أي شبكة ولا إرسال واتساب تلقائي — الرسائل تُنسخ يدوياً.
- الأسعار ثابتة مركزياً في `app/core/pricing.py`.
- الصور/الشعار اختياري: ضع `app/resources/images/logo.png` لإظهاره في المستند.
