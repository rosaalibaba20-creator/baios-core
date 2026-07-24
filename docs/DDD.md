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