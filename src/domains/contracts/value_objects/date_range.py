from datetime import date


class DateRange:

    def __init__(self, start_date: date, end_date: date):

        if end_date < start_date:
            raise ValueError(
                "End date cannot be earlier than start date."
            )

        self.start_date = start_date
        self.end_date = end_date

    @property
    def duration_days(self):

        return (self.end_date - self.start_date).days