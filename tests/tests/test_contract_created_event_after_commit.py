from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from bootstrap.container import Container
# Container = محفظه مرکزی ساخت وابستگی‌ها


class SpyDispatcher:
    # SpyDispatcher = توزیع‌کننده آزمایشی برای ثبت Eventهای منتشرشده

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = فهرست Eventهای منتشرشده

    def dispatch(self, event):
        # dispatch = انتشار Event
        # event = رویداد دریافت‌شده

        self.events.append(event)
        # ثبت Event برای بررسی در تست


class SpyUnitOfWork:
    # SpyUnitOfWork = واحد کاری آزمایشی

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = ثبت ترتیب عملیات تراکنش

    def run(self, operation):
        # run = اجرای عملیات در مرز تراکنش
        # operation = عملیات ایجاد قرارداد

        self.events.append("begin")
        # ثبت شروع تراکنش

        try:
            result = operation()
            # result = نتیجه عملیات

            self.events.append("commit")
            # ثبت Commit موفق

            return result
            # بازگرداندن نتیجه

        except Exception:
            # Exception = خطای اجرای عملیات

            self.events.append("rollback")
            # ثبت Rollback

            raise
            # ارسال دوباره خطا


def test_contract_created_event_is_dispatched_after_commit():
    # test_contract_created_event_is_dispatched_after_commit
    # = آزمون انتشار Event بعد از Commit موفق

    container = Container()
    # container = محفظه مرکزی وابستگی‌ها

    spy_dispatcher = SpyDispatcher()
    # spy_dispatcher = توزیع‌کننده آزمایشی

    spy_unit_of_work = SpyUnitOfWork()
    # spy_unit_of_work = واحد کاری آزمایشی

    use_case = container.create_contract_use_case
    # use_case = سناریوی ایجاد قرارداد

    use_case.dispatcher = spy_dispatcher
    # جایگزینی Dispatcher واقعی با Spy

    use_case.unit_of_work = spy_unit_of_work
    # جایگزینی UnitOfWork واقعی با Spy

    command = CreateContractCommand(
        contract_id="C-9100",       # شناسه قرارداد
        customer_id="CU-010",       # شناسه مشتری
        title="Test Insurance",     # عنوان قرارداد
        start_date="2026-10-01",    # تاریخ شروع
        end_date="2027-10-01",      # تاریخ پایان
    )

    contract = use_case.execute(
        command
    )
    # execute = اجرای سناریوی ایجاد قرارداد
    # contract = قرارداد ایجادشده

    assert contract.id == "C-9100"
    # بررسی شناسه قرارداد

    assert len(
        spy_dispatcher.events
    ) == 1
    # باید دقیقاً یک Event منتشر شده باشد

    event = spy_dispatcher.events[0]
    # event = Event منتشرشده

    assert event.contract_id == "C-9100"
    # بررسی شناسه قرارداد داخل Event

    assert spy_unit_of_work.events == [
        "begin",
        "commit",
    ]
    # بررسی ترتیب تراکنش
    # Event بعد از بازگشت موفق run منتشر شده است