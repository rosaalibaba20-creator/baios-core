# ثبت شواهد جلسهٔ تمرین پیوستهٔ باشگاه مشتریان

این ابزار برای یک جلسهٔ تمرین پیوستهٔ ۱۸مرحله‌ای (HMD-01 تا HMD-18) صورت‌جلسهٔ شاهددار می‌سازد. خودش تمرین را اجرا نمی‌کند و حکم PASS صادر نمی‌کند؛ نتیجهٔ هر مرحله را انسانِ مشاهده‌گر بر اساس چیزی که واقعاً دیده ثبت می‌کند. مراحل و معیار جاری هر مرحله از [تمرین پذیرش باشگاه مشتریان](L4_CUSTOMER_CLUB_REHEARSAL_FA.md) و [ماتریس شواهد](L4_ACCEPTANCE_EVIDENCE_MATRIX.csv) گرفته شده‌اند و با فرمان `steps` دیده می‌شوند.

فقط دادهٔ ساختگی وارد کنید: نام یا شمارهٔ مشتری واقعی، کلید فروشنده/مالک و هر رازی هرگز در مشاهده یا شناسهٔ شاهد نوشته نشود. برای ورودها فقط زمان ورود و صفحهٔ مقصد شاهد است.

## روند جلسه

۱. پیش از شروع، محیط sandbox scoped، فروشگاه مصنوعی مشخص همدان و نسخهٔ دقیق (commit) را آماده کنید؛ طبق [runbook پایلوت](CUSTOMER_CLUB_PILOT_RUNBOOK_FA.md) شناسهٔ درخواست و رویداد ساختگی را نگه دارید. فایل جلسه را بیرون از مخزن نگه دارید تا ناخواسته کامیت نشود.

```sh
python3 deploy/staging/rehearsal_recorder.py steps
python3 deploy/staging/rehearsal_recorder.py start ~/hmd-session.json \
  --seller "نام فروشندهٔ جلسه" --owner "نام مالک جلسه" --observer "نام مشاهده‌گر" \
  --environment "sandbox ساختگی همدان" --commit "<commit دقیق>"
```

۲. هر مرحله را همان لحظه و به ترتیب اجرا و ثبت کنید. نتیجه فقط یکی از `pass`، `fail` یا `blocked` است؛ برای `pass` شناسهٔ شاهد (مثل `X-Request-ID`، شناسهٔ عضو مصنوعی یا شناسهٔ رویداد Outbox) اجباری است و بدون آن ثبت رد می‌شود.

```sh
python3 deploy/staging/rehearsal_recorder.py record ~/hmd-session.json HMD-03 pass \
  --observation "عضو مصنوعی ثبت شد و شناسه برگشت" --evidence-id "<X-Request-ID>"
python3 deploy/staging/rehearsal_recorder.py record ~/hmd-session.json HMD-15 blocked \
  --observation "علت توقف و چیزی که دیده شد"
```

ثبت دوبارهٔ یک مرحله بدون `--replace` رد می‌شود تا اشتباه تایپی بی‌صدا روی شاهد قبلی ننشیند؛ اصلاح آگاهانه با `--replace` انجام و در صورت‌جلسه گفته شود.

۳. در پایان، تأیید انسانی جدا از نتیجهٔ مراحل ثبت می‌شود: فروشنده متن رضایت و ثبت مراجعه را و مالک تعریف مشتری بازگشتی، چهار شاخص و گزارش بازیابی‌شده را تأیید می‌کنند.

```sh
python3 deploy/staging/rehearsal_recorder.py signoff ~/hmd-session.json seller --statement "متن تأیید فروشنده"
python3 deploy/staging/rehearsal_recorder.py signoff ~/hmd-session.json owner --statement "متن تأیید مالک"
```

۴. گزارش فارسی و JSON را تولید و همراه فایل جلسه نگه دارید:

```sh
python3 deploy/staging/rehearsal_recorder.py report ~/hmd-session.json --out ~/hmd-report.md
python3 deploy/staging/rehearsal_recorder.py report ~/hmd-session.json --format json --out ~/hmd-report.json
```

## خواندن گزارش

- «تمرین کامل ثبت شده است» یعنی هر ۱۸ مرحله مشاهده و ثبت شده‌اند و مرحلهٔ مسدودی نیست؛ مرحلهٔ ناموفق هم اگر ثبت شده باشد جلسه کامل است، اما موفق نیست و در گزارش جدا نام برده می‌شود.
- اگر مرحله‌ای باز یا مسدود باشد، گزارش صریح می‌گوید تمرین کامل نشده و همان مراحل را فهرست می‌کند.
- حتی با ۱۸ نتیجهٔ موفق و هر دو تأیید انسانی، ابزار حکم نهایی نمی‌دهد (`verdict: not_issued`)؛ به‌روزرسانی ماتریس شواهد و هر تصمیم GO/NO-GO کار انسان و بیرون از این ابزار است.
