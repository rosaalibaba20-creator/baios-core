from threading import local


class UnitOfWork:
    def __init__(self, transaction):
        self.transaction = transaction
        self._state = local()

    def is_active(self):
        return getattr(self._state, "active", False)

    def begin(self):
        self.transaction.begin()
        self._state.active = True

    def commit(self):
        self.transaction.commit()
        self._state.active = False

    def rollback(self):
        try:
            self.transaction.rollback()
        finally:
            self._state.active = False

    def run(self, operation):
        self.begin()
        try:
            result = operation()
            self.commit()
            return result
        except BaseException as error:
            try:
                self.rollback()
            except Exception as rollback_error:
                error.add_note(f"Rollback failed: {rollback_error}")
            raise
