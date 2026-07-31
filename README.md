# Stick Nodes Clone (شخصی، سازگار با فرمت اصلی)

یک برنامه دسکتاپ (ویندوز/لینوکس) شبیه به **Stick Nodes** با هدف شخصی:
باز کردن/ویرایش/ذخیره فایل‌های `.nodes` (فرمت خودِ Stick Nodes) و اضافه کردن
قابلیت‌های دلخواه روی آن.

> نکته حقوقی: این پروژه یک پیاده‌سازی **clean-room** (از صفر) از فرمت فایل
> Stick Nodes است که از مستندات فرمت باینری (از جمله کتابخانه متن‌باز
> MIT‑licensed `sticknodes-rs`) استخراج شده. کد اختصاصی Stick Nodes کپی یا
> دی‌کامپایل نشده است.

## وضعیت فعلی (هسته آماده و تست‌شده)
- [x] خواندن/نوشتن باینری `.nodes` به صورت byte-identical round-trip
      (روی نسخه‌های ۱۷۶، ۲۴۸، ۳۰۰، ۴۰۳، ۴۲۳ + کانکتور + مسیر فشرده zlib)
- [x] مدل داده (Node / Stickfigure / Polyfill / Connector) و ریاضیات هندسی
- [x] **انیمیشن**: چندین کاراکتر (لایه) با افزودن/حذف/مرتب‌سازی، تایم‌لاین فریم‌ها،
      ویرایش pose فریم‌به‌فریم، پخش (fps) و onion skin
- [x] **مووی‌کلیپ** (MovieClip): فیگور متحرک قابل استفاده مجدد + نمونه‌های اینستنس
- [x] ذخیره/بارگذاری پروژه (` .snproj` — فرمت باز خودمان، سازگار با `.nodes` برای فیگورها)
- [x] رندرگر صحنه (SVG + Qt) با یک منبع primitives واحد
- [x] خروجی: SVG فریم جاری، SVG تمام فریم‌ها، توالی PNG، و GIF
- [x] CLI برای تست سریع بدون رابط گرافیکی
- [x] ویژگی‌های جدید: ایمپورت همه‌منظوره (`.nodes`/`.stk`/`.zip`/تصویر/`.gif`/`.mp3`)،
      کات‌اوت از عکس (ریگ با اعضای قابل انیمیت)، اشکال برداری (مستطیل/بیضی/متن)،
      شبکه+Snap، تم تاریک، کلیدهای میانبر، منوی راست‌کلیک، تویین خودکار
- [x] **۷۵ تست** (۳۶ فرمت + ۲۶ انیمیشن + ۱۳ قابلیت جدید) همگی رد میشن

> نکته: رابط گرافیکی PyQt6 روی دستگاه شما با `pip install PyQt6` اجرا میشه.
> محیط ساخت (sandbox) کتابخونهٔ سیستمی `libxkbcommon` رو نداره، پس اجرای
> مستقیم GUI اینجا تست نشد — ولی کد سینتکس‌چک شده و منطق رندر با خروجی SVG
> اعتبارسنجی شده.

## اجرا
```bash
pip install -r requirements.txt

# رابط گرافیکی (ویرایشگر انیمیشن)
python -m app.main_window

# ابزار خط فرمان
python -m app.cli make examples/stickman.svg     # رندر استیک‌من پیش‌فرض
python -m app.cli info path/to/file.nodes        # باز کردن فایل واقعی (تست سازگاری)
python -m app.cli svg  path/to/file.nodes out.svg # تبدیل به SVG
```

## ساخت فایل اجرایی (exe در ویندوز)
محیط ساخت فعلی لینوکسه و PyInstaller کراس‌کامپایل نمی‌کنه، پس خودِ فایل exe رو مستقیم اینجا نمی‌سازم — اما
دستور ساخت دقیقاً همینه و روی ویندوز exe رو می‌سازه (روی لینوکس هم ساخت رو تست کردم و موفق بود):

**روش ۱ (ساده — روی ویندوز خودت):**
۱. پایتون ۳.۱۱+ نصب کن (گزینهٔ «Add Python to PATH» رو بزن).
۲. فایل `build_windows.bat` رو دوبار‌کلیک کن.
۳. نتیجه: `dist\StickNodesClone.exe` (پرتابل، نیاز به نصب نداره).

**روش ۲ (بدون نیاز به پایتون — ابری):** فایل `.github/workflows/build.yml` رو همراه پروژه تو یه ریپوزیتوری گیت‌هاب آپلود کن،
تب Actions → «Build Windows EXE» را اجرا کن؛ فایل `StickNodesClone.exe` در انتها به صورت Artifact قابل دانلوده.

دستور پایه:
```bash
pip install -r requirements.txt
pyinstaller --onefile --windowed --name StickNodesClone app/main_window.py
```

## ساختار پروژه
```
sticknodes_clone/
├── sticknodes_compat/
│   ├── model.py          # مدل داده + هندسه (Stickfigure/Node/Polyfill/Connector)
│   ├── io_nodes.py       # خواندن/نوشتن باینری .nodes (نسخه‌محور)
│   ├── model_anim.py     # پروژه انیمیشن (SceneObject / MovieClip / Project)
│   ├── render_svg.py     # رندر SVG (فیگور)
│   ├── render_scene.py   # رندر صحنه (primitives مشترک SVG/Qt)
│   ├── render_qt.py      # رندر QPainter (فیگور + صحنه)
│   └── defaults.py       # سازنده استیک‌من پیش‌فرض
├── app/
│   ├── main_window.py    # ویرایشگر انیمیشن PyQt6
│   └── cli.py            # ابزار خط فرمان
├── tests/                # ۶۲ تست (test_roundtrip + test_anim)
└── examples/             # stickman.svg / stickman.nodes / demo.snproj
```

## قدم بعدی (با توافق کاربر)
- فرمت پروژه (انیمیشن/فریم‌ها) — `.nodes` فقط فیگوره؛ برای انیمیشن باید
  فرمت پروژه خودمون رو طراحی کنیم (یا `.stknds` رو بعداً بررسی کنیم).
- قابلیت‌های جدید که کاربر می‌خواد (رابط سفارشی‌تر + تنظیمات بیشتر).

## نحوه تست سازگاری با فایل‌های واقعی
فایل `.nodes` خودتون رو با این دستور باز کنید؛ اگر بدون خطا پارس بشه و SVG
خروجی شبیه فیگورتون باشه، یعنی سازگاری ۱۰۰٪ برقراره:
```bash
python -m app.cli svg your_file.nodes out.svg
```
