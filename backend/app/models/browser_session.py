from sqlalchemy import BigInteger, Column, ForeignKey, String
from ..database.connection import Base


class BrowserSession(Base):
    __tablename__ = "browser_sessions"
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(BigInteger, nullable=False, index=True)
