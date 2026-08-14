class FakeTransaction:
    # FakeTransaction = تراکنش آزمایشی

    def __init__(self):
        # __init__ = سازنده

        self.begin_called = False
        # begin_called = آیا تراکنش شروع شده؟

        self.commit_called = False
        # commit_called = آیا تراکنش ثبت شده؟

        self.rollback_called = False
        # rollback_called = آیا تراکنش لغو شده؟

    def begin(self):
        # begin = شروع تراکنش

        self.begin_called = True
        # ثبت اجرای begin

    def commit(self):
        # commit = ثبت تراکنش

        self.commit_called = True
        # ثبت اجرای commit

    def rollback(self):
        # rollback = لغو تراکنش

        self.rollback_called = True
        # ثبت اجرای rollback


def test_unit_of_work_run_commits_successfully():
    # آزمون اجرای موفق عملیات

    from infrastructure.database.unit_of_work import UnitOfWork
    # UnitOfWork = واحد کاری

    transaction = FakeTransaction()
    # transaction = تراکنش آزمایشی

    unit_of_work = UnitOfWork(
        transaction
    )
    # ساخت واحد کاری

    result = unit_of_work.run(
        lambda: "SUCCESS"
    )
    # run = اجرای عملیات در مرز تراکنش
    # lambda = عملیات کوچک آزمایشی

    assert result == "SUCCESS"
    # بررسی نتیجه

    assert transaction.begin_called is True
    # begin باید اجرا شده باشد

    assert transaction.commit_called is True
    # commit باید اجرا شده باشد

    assert transaction.rollback_called is False
    # rollback نباید اجرا شده باشد


def test_unit_of_work_run_rolls_back_on_failure():
    # آزمون لغو تراکنش هنگام شکست عملیات

    from infrastructure.database.unit_of_work import UnitOfWork
    # UnitOfWork = واحد کاری

    transaction = FakeTransaction()
    # transaction = تراکنش آزمایشی

    unit_of_work = UnitOfWork(
        transaction
    )
    # ساخت واحد کاری

    def failing_operation():
        # failing_operation = عملیات عمداً شکست‌خورده

        raise RuntimeError(
            "Operation failed"
        )
        # ایجاد خطای عمدی

    try:
        unit_of_work.run(
            failing_operation
        )
        # اجرای عملیات شکست‌خورده

        assert False
        # این خط نباید اجرا شود

    except RuntimeError as error:
        # RuntimeError = خطای زمان اجرا

        assert str(error) == "Operation failed"
        # بررسی پیام خطا

    assert transaction.begin_called is True
    # begin باید اجرا شده باشد

    assert transaction.commit_called is False
    # commit نباید اجرا شده باشد

    assert transaction.rollback_called is True
    # rollback باید اجرا شده باشد