from pydantic import BaseModel

from app.schemas.analytics import RatingPoint


class SentimentCount(BaseModel):
    sentiment: str
    count: int


class ReviewSummary(BaseModel):
    total: int
    avg_rating: float
    sentiment_counts: list[SentimentCount]
    rating_distribution: list[RatingPoint]
    reply_rate: float
    packaging_complaint_count: int = 0
    logistics_complaint_count: int = 0
    adjusted_rating_avg: float = 0.0
