from datetime import date

class Cleaning:
    def __init__(self, apartment_id, cleaning_date, status="Scheduled"):
        self.apartment_id = apartment_id
        self.cleaning_date = cleaning_date
        self.status = status

    def to_dict(self):
        return {
            "apartment_id": self.apartment_id,
            "cleaning_date": self.cleaning_date.isoformat(),
            "status": self.status
        }
