from service.sdk.service_requests.service_jobs import ServiceJobs
from service.sdk.service_requests.service_orders import ServiceOrders


class ServiceApi:
    """
    Aggregates every Service{Domain} client as an attribute. This is
    what tests import — see the `service` fixture in tests/fixtures/.
    """

    def __init__(self) -> None:
        self.orders = ServiceOrders()
        self.jobs = ServiceJobs()
