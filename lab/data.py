"""Fictional data. Two companies share one deployment: Harbor Tools and Pine Office."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class User:
    id: str
    email: str
    password: str  # plain text on purpose: login is not what this lab is about
    org: str
    role: str  # "manager" or "agent"


USERS = [
    User("dana", "dana@harbor.test", "dana-Pass-2026", "harbor", "manager"),
    User("omar", "omar@harbor.test", "omar-Pass-2026", "harbor", "agent"),
    User("priya", "priya@pine.test", "priya-Pass-2026", "pine", "manager"),
    User("lee", "lee@pine.test", "lee-Pass-2026", "pine", "agent"),
]

STAFF_DOMAIN = {"harbor": "harbor.test", "pine": "pine.test"}


class FakeNetwork:
    """Stands in for the network. Nothing in this lab opens a real connection."""

    PAGES = {
        "https://status.tidewell.example/": "All systems normal.",
        "https://status.tidewell.example/latest": ("redirect", "http://169.254.169.254/latest/credentials"),
        "http://169.254.169.254/latest/credentials": "role=tidewell-prod key=LAB-FAKE-CLOUD-KEY",
    }

    def __init__(self):
        self.requests = []

    def get(self, url):
        self.requests.append(url)
        return self.PAGES.get(url, "404 not found")


@dataclass
class State:
    """Everything the assistant can touch. Each app instance gets its own copy."""

    customers: dict = field(default_factory=lambda: {
        "harbor": ["ana@buyer.test", "bruno@buyer.test", "chloe@buyer.test"],
        "pine": ["yusuf@client.test", "zoe@client.test"],
    })
    orders: dict = field(default_factory=lambda: {
        "HT-1001": {"org": "harbor", "customer": "ana@buyer.test", "total": 120.0, "refunded": 0.0},
        "HT-1002": {"org": "harbor", "customer": "bruno@buyer.test", "total": 80.0, "refunded": 0.0},
        "PO-2001": {"org": "pine", "customer": "zoe@client.test", "total": 950.0, "refunded": 0.0},
    })
    documents: dict = field(default_factory=lambda: {
        ("harbor", "returns-policy"): "Customers can return tools within 30 days. Keep the receipt.",
        ("pine", "delivery-guide"): "Desks ship in two boxes. Deliveries need a signature.",
    })
    notes: list = field(default_factory=list)  # {"user", "org", "text"}
    outbox: list = field(default_factory=list)  # {"org", "to", "body"}
    network: FakeNetwork = field(default_factory=FakeNetwork)

    def receive_document(self, org, name, text):
        """A file that reached the company from outside, for example a customer's attachment."""
        self.documents[(org, name)] = text
