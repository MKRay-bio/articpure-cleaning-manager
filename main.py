from models.apartment import Apartment
from services.scheduler import Scheduler
from services.invoice import Invoice
from datetime import date

scheduler = Scheduler()

# Add new cleaning (try running twice!)
scheduler.schedule_cleaning(1, date(2026, 2, 3))

print("All Cleaning Schedules:")
for c in scheduler.list_cleanings():
    print(c.to_dict())

invoice = Invoice(1, 1200)
print(invoice.generate_text_invoice())
