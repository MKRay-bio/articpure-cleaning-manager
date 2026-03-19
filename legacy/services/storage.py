import json
from datetime import date
from models.cleaning import Cleaning

CLEANING_FILE = "data/cleanings.json"


def save_cleanings(cleanings):
    with open(CLEANING_FILE, "w") as f:
        json.dump([c.to_dict() for c in cleanings], f, indent=4)


def load_cleanings():
    try:
        with open(CLEANING_FILE, "r") as f:
            data = json.load(f)
            cleanings = []
            for item in data:
                cleaning = Cleaning(
                    apartment_id=item["apartment_id"],
                    cleaning_date=date.fromisoformat(item["cleaning_date"]),
                    status=item["status"]
                )
                cleanings.append(cleaning)
            return cleanings
    except FileNotFoundError:
        return []
