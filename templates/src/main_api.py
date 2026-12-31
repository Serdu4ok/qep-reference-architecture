from api_client.api_requests.auth_api import AuthAPI
from api_client.api_requests.catalog_api import CatalogAPI
from api_client.api_requests.customer_api import CustomerAPI
from api_client.api_requests.fulfilment_api import FulfilmentAPI
from api_client.api_requests.order_api import OrderAPI
from api_client.api_requests.payment_api import PaymentAPI
from api_client.api_support import ApiSupport


class MainApi:
    """
    Aggregates every area's *API class behind a single object — one
    attribute per area, all sharing one ApiSupport transport.

    Register a new area here once you've built its Payload + API
    classes in api_client/:

        self.invoices = InvoiceAPI(self._api_client)

    Usage in tests via the api() fixture — see tests/fixtures/.
    """

    def __init__(self, api_client: ApiSupport | None = None) -> None:
        self._api_client = api_client or ApiSupport()
        self.auth = AuthAPI(self._api_client)
        self.customers = CustomerAPI(self._api_client)
        self.catalog = CatalogAPI(self._api_client)
        self.orders = OrderAPI(self._api_client)
        self.payments = PaymentAPI(self._api_client)
        self.fulfilment = FulfilmentAPI(self._api_client)

    def set_token(self, token: str | None) -> None:
        self._api_client.set_token(token)

    def get_token(self) -> str | None:
        return self._api_client.get_token()

    def clear_session(self) -> None:
        self._api_client.clear_session()
