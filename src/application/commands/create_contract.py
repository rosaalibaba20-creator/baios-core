from uuid import UUID


class CreateContractCommand:
    # CreateContractCommand = دستور ایجاد قرارداد

    def __init__(
        self,
        contract_id,   # شناسه قرارداد
        customer_id,   # شناسه مشتری
        title,         # عنوان قرارداد
        start_date,    # تاریخ شروع قرارداد
        end_date,      # تاریخ پایان قرارداد
        *,
        request_id: UUID | None = None,
    ):
        self.contract_id = contract_id
        self.customer_id = customer_id
        self.title = title
        self.start_date = start_date
        self.end_date = end_date
        self.request_id = request_id
