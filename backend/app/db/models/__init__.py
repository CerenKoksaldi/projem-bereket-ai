# Import all models here so Base.metadata.create_all() sees their table definitions.
# Order matters for FK resolution: BusinessProfile first (parent of most), then Product,
# then Order, then the FK-referencing tables.
from app.db.models.business_profile import BusinessProfile
from app.db.models.fixed_expense import FixedExpense
from app.db.models.category import Category
from app.db.models.product import Product
from app.db.models.order import Order, OrderItem
from app.db.models.return_item import ReturnItem
from app.db.models.review import Review
from app.db.models.competitor_product import CompetitorProduct
from app.db.models.marketplace import MarketplaceAccount, MarketplaceListing

__all__ = [
    "BusinessProfile",
    "FixedExpense",
    "Category",
    "Product",
    "Order",
    "OrderItem",
    "ReturnItem",
    "Review",
    "CompetitorProduct",
    "MarketplaceAccount",
    "MarketplaceListing",
]
