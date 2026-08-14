from application.commands.create_contract import (
    CreateContractCommand,
)
# CreateContractCommand = دستور ایجاد قرارداد


class CreateContractHandler:
    # CreateContractHandler = پردازشگر Command ایجاد قرارداد


    def __init__(
        self,
        use_case,
    ):
        # use_case = سناریوی کاربردی ایجاد قرارداد

        self.use_case = use_case
        # ذخیره UseCase


    def handle(
        self,
        command: CreateContractCommand,
    ):
        # handle = اجرای Command

        return self.use_case.execute(
            command
        )
        # اجرای منطق اصلی در UseCase