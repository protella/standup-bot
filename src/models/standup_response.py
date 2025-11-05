"""StandupResponse model."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, JSON, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from src.database import Base


class StandupResponse(Base):
    """User's standup response."""

    __tablename__ = "standup_responses"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(
        Integer,
        ForeignKey("standup_schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(String, nullable=False, index=True)
    channel_id = Column(String, nullable=False)

    # Thread support
    thread_ts = Column(String, nullable=True)

    # Message tracking (for edits)
    message_ts = Column(String, nullable=True)  # Slack message timestamp for editing

    # Response data
    answers = Column(JSON, nullable=False)  # {"Q1": "Answer1", "Q2": "Answer2"}

    # Timestamps
    submitted_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    schedule = relationship("StandupSchedule", back_populates="responses")

    # Indexes
    __table_args__ = (
        Index("idx_user_date_lookup", "schedule_id", "user_id", "submitted_at"),
    )

    def __repr__(self):
        return f"<StandupResponse(id={self.id}, user_id={self.user_id}, schedule_id={self.schedule_id})>"
