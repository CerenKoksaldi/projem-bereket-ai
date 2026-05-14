# Import all models here so Base.metadata.create_all() sees their table definitions.
# Order matters for FK resolution: Product first, then Order, then the FK-referencing tables.
from app.db.models.product import Product
from app.db.models.order import Order, OrderItem
from app.db.models.return_item import ReturnItem
from app.db.models.review import Review
from app.db.models.competitor_product import CompetitorProduct

__all__ = [
    "Product",
    "Order",
    "OrderItem",
    "ReturnItem",
    "Review",
    "CompetitorProduct",
]
