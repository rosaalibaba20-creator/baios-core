from dataclasses import dataclass
# dataclass = ساخت خودکار کلاس ساده برای نگهداری داده

from datetime import datetime
# datetime = نوع داده تاریخ و زمان


@dataclass
class ContractModel:
    # ContractModel = مدل قرارداد در لایه دیتابیس

    id: str
    # id = شناسه قرارداد

    customer_id: str
    # customer_id = شناسه مشتری

    title: str
    # title = عنوان قرارداد

    start_date: str
    # start_date = تاریخ شروع قرارداد

    end_date: str
    # end_date = تاریخ پایان قرارداد

    created_at: datetime
    # created_at = زمان ایجاد قرارداد

    updated_at: datetime
    # updated_at = زمان آخرین تغییر قرارداد