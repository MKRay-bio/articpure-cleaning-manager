from models.cleaning import Cleaning
from services.storage import save_cleanings, load_cleanings

class Scheduler:
    def __init__(self):
        self.cleanings = load_cleanings()

    def schedule_cleaning(self, apartment_id, cleaning_date):
        cleaning = Cleaning(apartment_id, cleaning_date)
        self.cleanings.append(cleaning)
        save_cleanings(self.cleanings)

    def list_cleanings(self):
        return self.cleanings
