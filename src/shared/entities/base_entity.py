from datetime import datetime
from uuid import uuid4


class BaseEntity:
    def __init__(self):
        self.id = str(uuid4())
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        self.is_active = True