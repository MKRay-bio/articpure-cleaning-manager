class Apartment:
    def __init__(self, apartment_id, name, address):
        self.apartment_id = apartment_id
        self.name = name
        self.address = address

    def to_dict(self):
        return {
            "id": self.apartment_id,
            "name": self.name,
            "address": self.address
        }
