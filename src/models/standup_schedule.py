"""StandupSchedule model."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, JSON, DateTime, Index
from sqlalchemy.orm import relationship
from src.database import Base


class StandupSchedule(Base):
    """Standup schedule configuration."""

    __tablename__ = "standup_schedules"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    channel_id = Column(String, nullable=False, index=True)
    creator_user_id = Column(String, nullable=False, index=True)

    # Time stored in UTC (HH:MM format)
    schedule_time = Column(String, nullable=False)  # "14:00" (UTC)
    timezone = Column(String, nullable=False)  # "America/Chicago"

    # Active days (0=Monday, 6=Sunday)
    active_days = Column(JSON, nullable=False)  # [0, 1, 2, 3, 4]

    # Standup configuration
    questions = Column(JSON, nullable=False)  # ["Q1", "Q2", "Q3"]
    post_location = Column(String, nullable=False)  # "channel" or "thread"
    mention_here = Column(Boolean, default=False)

    # Status
    is_active = Column(Boolean, default=True, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    responses = relationship(
        "StandupResponse", back_populates="schedule", cascade="all, delete-orphan"
    )
    executions = relationship(
        "JobExecutionLog", back_populates="schedule", cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (Index("idx_schedule_lookup", "is_active", "schedule_time"),)

    def __repr__(self):
        return f"<StandupSchedule(id={self.id}, name={self.name}, time={self.schedule_time})>"
