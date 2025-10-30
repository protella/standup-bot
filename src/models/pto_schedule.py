"""PTOSchedule model."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Date, JSON, DateTime, Index
from src.database import Base


class PTOSchedule(Base):
    """PTO/Out of office schedule."""

    __tablename__ = "pto_schedules"

    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    user_name = Column(String, nullable=False)

    # Date range
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False, index=True)
    note = Column(String, nullable=True)

    # Announcement channels
    announcement_channels = Column(JSON, nullable=False)  # ["C123", "C456"]

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Indexes
    __table_args__ = (Index("idx_date_range_lookup", "start_date", "end_date"),)

    def __repr__(self):
        return f"<PTOSchedule(id={self.id}, user_id={self.user_id}, dates={self.start_date}-{self.end_date})>"
