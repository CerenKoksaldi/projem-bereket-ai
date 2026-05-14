from pydantic import BaseModel


class DashboardCounts(BaseModel):
    """Row counts for all six entities — used by /dashboard/counts and /demo/reset."""

    products: int
    orders: int
    order_items: int
    returns: int
    reviews: int
    competitors: int
