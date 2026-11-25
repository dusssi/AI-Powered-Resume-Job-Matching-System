"""Shared, bounded counters; never store IP addresses or email addresses."""
from sqlalchemy import BigInteger, Column, Integer, String

from ..database.connection import Base


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    key = Column(String(64), primary_key=True)
    expires_at = Column(BigInteger, nullable=False, index=True)
    attempts = Column(Integer, nullable=False)
