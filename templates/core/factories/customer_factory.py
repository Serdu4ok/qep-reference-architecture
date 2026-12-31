import uuid

from core.factories.base_factory import BaseFactory
from core.models.customer import AddressDetails, CustomerDetails


class CustomerFactory(BaseFactory[CustomerDetails]):
    """
    Realistic customer data. Emails get a random suffix so hundreds of
    concurrent flows never collide on the backend's unique-email rule,
    and use the reserved `.test` domain so nothing can ever be mailed.
    """

    def create(self, **overrides) -> CustomerDetails:
        first = self.faker.first_name()
        last = self.faker.last_name()
        fields = {
            "first_name": first,
            "last_name": last,
            "email": (
                f"{first}.{last}.{uuid.uuid4().hex[:8]}@example.test".lower()
            ),
            "phone": self.faker.numerify("+1-555-###-####"),
        }
        fields.update(overrides)
        return CustomerDetails(**fields)


class AddressFactory(BaseFactory[AddressDetails]):
    """Address data; pass type="shipping" or type="billing"."""

    def create(self, **overrides) -> AddressDetails:
        fields = {
            "type": "shipping",
            "line1": self.faker.street_address(),
            "city": self.faker.city(),
            "postal_code": self.faker.postcode(),
            "country": "US",
        }
        fields.update(overrides)
        return AddressDetails(**fields)
