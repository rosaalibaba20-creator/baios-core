from shared.entities.base_entity import BaseEntity
# BaseEntity = موجودیت پایه

class Contract(BaseEntity):
    # Contract = موجودیت قرارداد

    def __init__(
        self,
        title,       # عنوان قرارداد
        start_date,  # تاریخ شروع
        end_date,    # تاریخ پایان
        customer     # مشتری / شناسه یا شیء مشتری
    ):
        super().__init__()
        # اجرای سازنده Entity پایه

        self.title = title
        self.start_date = start_date
        self.end_date = end_date
        self.customer = customer