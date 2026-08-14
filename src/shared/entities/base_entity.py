from datetime import datetime, UTC
# datetime = ابزار تاریخ و زمان
# UTC = منطقه زمانی استاندارد جهانی


class BaseEntity:
    # BaseEntity = موجودیت پایه مشترک

    def __init__(self):
        # __init__ = سازنده موجودیت

        self.created_at = datetime.now(UTC)
        # created_at = زمان ایجاد موجودیت
        # now(UTC) = زمان فعلی با منطقه زمانی UTC

        self.updated_at = datetime.now(UTC)
        # updated_at = زمان آخرین به‌روزرسانی