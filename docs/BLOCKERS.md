# موانع و وابستگی‌ها

| مورد | اثر | اقدام بعدی |
| --- | --- | --- |
| انتخاب پایلوت و قابلیت ارزش روزانه | معیار واقعی پذیرش Business Domain و Daily Value Feature باز است. Policy Context گزینهٔ مستند است. | کار مستقل Core، Contract Sandbox و Database ادامه پیدا کند. هنگام نیاز به تصمیم پایلوت، فرایند و معیار ارزش با مالک قطعی شود. |
| مجوز استقرار و دادهٔ واقعی | آزمون توسعه و CI با دادهٔ ساختگی انجام می‌شود. استقرار عملیاتی و انتقال دادهٔ مشتری به تأیید مالک نیاز دارد. | مسیر محلی و CI را تکمیل کنید و شواهد دروازهٔ استقرار را ثبت کنید. |

بررسی هویت و Migration ۳ در [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44703803671) روی PostgreSQL 16 موفق بود. انتخاب فرایند تجاری، معیار ارزش روزانه و مجوز پایلوت واقعی همچنان به تصمیم مالک وابسته‌اند. ثبت نتیجهٔ عملیات در [PR #15](https://github.com/rosaalibaba20-creator/baios-core/pull/15) و [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704515345) تأیید شد. آزمون یکپارچهٔ Sandbox با دادهٔ ساختگی در [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44704890753) موفق شد. تمرین بازیابی آزمایشگاهی با PostgreSQL 16 تأیید شد. [PR #18](https://github.com/rosaalibaba20-creator/baios-core/pull/18) · [CI روی main](https://github.com/rosaalibaba20-creator/baios-core/actions/runs/44708329790). تمرین اثر جانبی ساختگی مصرف‌کننده در دسترس است. ساخت سوکت محلی PostgreSQL با کنترل محیط مسدود است و بررسی PostgreSQL به job ایزولهٔ GitHub متکی است. شکست ذخیرهٔ نتیجه با لاگ شناسهٔ ردیابی و نتیجهٔ خالی قابل تشخیص است.

مانع موقتی ادغام PR شمارهٔ ۲ با ادغام موفق در `3b1dc65` رفع شد.
