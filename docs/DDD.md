# Value Object

تعریف

شیئی که هویت مستقل ندارد.

تنها ارزش آن مهم است.

---

نمونه‌ها

Address

Money

DateRange

GeoLocation

PhoneNumber

Email

---

تفاوت با Entity

Entity

↓

Identity

↓

Lifecycle

↓

Behavior

Value Object

↓

No Identity

↓

Immutable

↓

Validation
# Domain Event

تعریف

هر اتفاق مهمی که در Domain رخ می‌دهد.

---

نمونه‌ها

ContractCreated

CitizenRegistered

BusinessJoined

MeetingScheduled

InvoicePaid

FamilyRegistered

---

اصل مهم

Event

فقط خبر می‌دهد.

تصمیم نمی‌گیرد.

Business Logic

داخل Event

قرار نمی‌گیرد.
# Event Bus (اتوبوس رویداد)

## تعریف

Event Bus مسئول انتقال رویدادها بین بخش‌های مختلف سیستم است.

---

## وظایف

- دریافت Event
- یافتن مشترک‌ها (Subscribers)
- ارسال Event به Handlerهای مربوط

---

## مزایا

- کاهش وابستگی (Loose Coupling)
- توسعه‌پذیری بالا
- اضافه شدن قابلیت‌های جدید بدون تغییر Entity
- مناسب برای معماری Microservices و Multi-Agent

---

## قانون طلایی

Entity → Event → Event Bus → Handlers

هیچ Entity نباید مستقیماً Service یا Agent دیگری را فراخوانی کند.