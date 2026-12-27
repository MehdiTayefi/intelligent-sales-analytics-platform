from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Product:
    id: str
    name: str
    category: str
    price: str
    popularity: int


PRODUCTS = (
    Product("PRD-101", "Laptop", "Electronics", "1200.00", 4),
    Product("PRD-102", "Headphones", "Electronics", "89.90", 14),
    Product("PRD-103", "Smartphone", "Electronics", "699.00", 7),
    Product("PRD-104", "Monitor", "Electronics", "229.00", 8),
    Product("PRD-105", "Running Shoes", "Sports", "79.95", 13),
    Product("PRD-106", "Yoga Mat", "Sports", "29.90", 9),
    Product("PRD-107", "Coffee Maker", "Home", "119.00", 11),
    Product("PRD-108", "Desk Lamp", "Home", "39.90", 12),
    Product("PRD-109", "Backpack", "Accessories", "49.95", 14),
    Product("PRD-110", "Water Bottle", "Accessories", "19.95", 18),
)

CITIES = ("Berlin", "Hamburg", "Munich", "Frankfurt", "Cologne", "Stuttgart", "Leipzig")
