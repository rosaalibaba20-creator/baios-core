from datetime import datetime, UTC
# datetime = ابزار تاریخ و زمان
# UTC = منطقه زمانی استاندارد جهانی


class ContractCreated:
    # ContractCreated = رویداد «قرارداد ایجاد شد»

    def __init__(self, contract_id):
        # __init__ = سازنده رویداد
        # contract_id = شناسه قرارداد

        self.contract_id = contract_id
        # contract_id = شناسه قراردادی که ایجاد شده

        self.occurred_at = datetime.now(UTC)
        # occurred_at = زمان وقوع رویداد
        # datetime.now(UTC) = زمان فعلی با منطقه زمانی UTC