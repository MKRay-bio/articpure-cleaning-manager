from datetime import date

class Invoice:
    def __init__(self, apartment_id, amount):
        self.apartment_id = apartment_id
        self.amount = amount
        self.date = date.today()

    def generate_text_invoice(self):
        return f"""
        INVOICE
        Apartment ID: {self.apartment_id}
        Amount: {self.amount} NOK
        Date: {self.date}
        """
