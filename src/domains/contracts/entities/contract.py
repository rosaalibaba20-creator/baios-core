from src.shared.entities.base_entity import BaseEntity


class Contract(BaseEntity):

    def __init__(
        self,
        title,
        start_date,
        end_date,
        customer
    ):
        super().__init__()

        self.title = title
        self.start_date = start_date
        self.end_date = end_date
        self.customer = customer