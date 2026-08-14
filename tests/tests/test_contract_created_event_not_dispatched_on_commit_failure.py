from application.commands.create_contract import CreateContractCommand
# CreateContractCommand = دستور ایجاد قرارداد

from bootstrap.container import Container
# Container = محفظه مرکزی ساخت وابستگی‌ها


class SpyDispatcher:
    # SpyDispatcher = توزیع‌کننده آزمایشی برای ثبت Eventها

    def __init__(self):
        # __init__ = سازنده

        self.events = []
        # events = فهرست Eventهای منتشرشده

    def dispatch(self, event):
        # dispatch = انتشار Event
        # event = رویداد دریافت‌شده

        self.events.append(event)
        # ثبت Event


class CommitFailingUnitOfWork:
    # CommitFailingUnitOfWork = واحد کاری که Commit آن عمداً شکست می‌خورد

    def __init__(self):
        # __init__ = سازنده

        self.begin_called = False
        # begin_called = آیا تراکنش شروع شده است؟

        self.commit_called = False
        # commit_called = آیا Commit اجرا شده است؟

        self.rollback_called = False
        # rollback_called = آیا Rollback اجرا شده است؟

    def run(self, operation):
        # run = اجرای عملیات در مرز تراکنش
        # operation = عملیات ایجاد قرارداد

        self.begin_called = True
        # ثبت شروع تراکنش

        try:
            operation()
            # اجرای عملیات

            self.commit_called = True
            # ثبت تلاش برای Commit

            raise RuntimeError(
                "Commit failed"
            )
            # ایجاد خطای عمدی هنگام Commit

        except RuntimeError:
            # RuntimeError = خطای زمان اجرا

            self.rollback_called = True
            # ثبت اجرای Rollback

            raise
            # ارسال دوباره خطا


def test_contract_created_event_is_not_dispatched_when_commit_fails():
    # test_contract_created_event_is_not_dispatched_when_commit_fails
    # = آزمون عدم انتشار Event هنگام شکست Commit

    container = Container()
    # container = محفظه مرکزی وابستگی‌ها

    spy_dispatcher = SpyDispatcher()
    # spy_dispatcher = توزیع‌کننده آزمایشی

    failing_unit_of_work = CommitFailingUnitOfWork()
    # failing_unit_of_work = واحد کاری با Commit شکست‌خورده

    use_case = container.create_contract_use_case
    # use_case = سناریوی ایجاد قرارداد

    use_case.dispatcher = spy_dispatcher
    # جایگزینی Dispatcher واقعی با Spy

    use_case.unit_of_work = failing_unit_of_work
    # جایگزینی UnitOfWork واقعی با نسخه آزمایشی

    command = CreateContractCommand(
        contract_id="C-9200",       # شناسه قرارداد
        customer_id="CU-011",       # شناسه مشتری
        title="Commit Failure Test",# عنوان قرارداد
        start_date="2026-11-01",    # تاریخ شروع
        end_date="2027-11-01",      # تاریخ پایان
    )

    try:
        use_case.execute(
            command
        )
        # execute = اجرای سناریوی ایجاد قرارداد

        assert False
        # اجرای موفق در این تست نباید اتفاق بیفتد

    except RuntimeError as error:
        # RuntimeError = خطای زمان اجرا

        assert str(error) == "Commit failed"
        # بررسی خطای Commit

    assert failing_unit_of_work.begin_called is True
    # تراکنش باید شروع شده باشد

    assert failing_unit_of_work.commit_called is True
    # Commit باید تلاش شده باشد

    assert failing_unit_of_work.rollback_called is True
    # Rollback باید اجرا شده باشد

    assert len(
        spy_dispatcher.events
    ) == 0
    # هیچ Eventی نباید منتشر شده باشد