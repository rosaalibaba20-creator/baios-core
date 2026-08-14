from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from bootstrap.container import Container
# Container = محفظه مرکزی ساخت وابستگی‌ها


class FailingContractRepository:
    # FailingContractRepository = مخزن آزمایشی که عمداً خطا ایجاد می‌کند

    def save(self, contract):
        # save = ذخیره قرارداد
        # contract = قرارداد موردنظر برای ذخیره

        raise RuntimeError(
            "Repository save failed"
        )
        # ایجاد خطای عمدی


class FakeUnitOfWork:
    # FakeUnitOfWork = واحد کاری جعلی برای آزمون

    def __init__(self):
        # __init__ = سازنده

        self.begin_called = False
        # begin_called = آیا تراکنش شروع شده است؟

        self.commit_called = False
        # commit_called = آیا تراکنش ثبت نهایی شده است؟

        self.rollback_called = False
        # rollback_called = آیا تراکنش لغو شده است؟

    def begin(self):
        # begin = شروع تراکنش

        self.begin_called = True
        # ثبت اجرای begin

    def commit(self):
        # commit = ثبت نهایی تراکنش

        self.commit_called = True
        # ثبت اجرای commit

    def rollback(self):
        # rollback = لغو تراکنش

        self.rollback_called = True
        # ثبت اجرای rollback

    def run(self, operation):
        # run = اجرای عملیات در مرز تراکنش
        # operation = عملیاتی که باید اجرا شود

        self.begin()
        # begin = شروع تراکنش

        try:
            result = operation()
            # result = نتیجه عملیات

            self.commit()
            # commit = ثبت نهایی تراکنش

            return result
            # بازگرداندن نتیجه موفق

        except Exception:
            # Exception = خطای رخ‌داده هنگام اجرای عملیات

            self.rollback()
            # rollback = لغو تراکنش

            raise
            # ارسال دوباره همان خطا


def test_create_contract_rolls_back_when_repository_fails():
    # test_create_contract_rolls_back_when_repository_fails
    # = آزمون لغو تراکنش هنگام شکست Repository

    container = Container()
    # container = محفظه مرکزی وابستگی‌ها

    failing_repository = FailingContractRepository()
    # failing_repository = مخزن عمداً خراب

    fake_unit_of_work = FakeUnitOfWork()
    # fake_unit_of_work = واحد کاری آزمایشی

    use_case = container.create_contract_use_case
    # use_case = سناریوی ایجاد قرارداد

    use_case.contract_repository = failing_repository
    # جایگزینی Repository واقعی با Repository آزمایشی

    use_case.unit_of_work = fake_unit_of_work
    # جایگزینی UnitOfWork واقعی با نسخه آزمایشی

    command = CreateContractCommand(
        contract_id="C-9001",       # شناسه قرارداد
        customer_id="CU-009",       # شناسه مشتری
        title="Test Insurance",     # عنوان قرارداد
        start_date="2026-09-01",    # تاریخ شروع
        end_date="2027-09-01",      # تاریخ پایان
    )

    try:
        use_case.execute(
            command
        )
        # execute = اجرای سناریوی ایجاد قرارداد

        assert False
        # این خط نباید اجرا شود

    except RuntimeError as error:
        # RuntimeError = خطای زمان اجرا

        assert str(error) == "Repository save failed"
        # بررسی پیام خطای Repository

    assert fake_unit_of_work.begin_called is True
    # بررسی اینکه تراکنش شروع شده است

    assert fake_unit_of_work.rollback_called is True
    # بررسی اجرای Rollback

    assert fake_unit_of_work.commit_called is False
    # بررسی اینکه Commit اجرا نشده است