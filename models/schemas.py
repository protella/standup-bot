"""
Database models for the Standup Bot.
"""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Date, JSON, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class StandupSchedule(Base):
    """Model for standup schedule configuration."""

    __tablename__ = "standup_schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)  # User-defined schedule name/label
    channel_id = Column(String, nullable=False, index=True)
    creator_user_id = Column(String, nullable=False, index=True)
    schedule_time = Column(String, nullable=False)  # Time in UTC (HH:MM format)
    timezone = Column(String, nullable=False)  # e.g., "America/New_York"
    active_days = Column(JSON, nullable=False)  # List of integers [0-6], 0=Monday
    post_location = Column(String, nullable=False)  # "channel" or "thread"
    mention_here = Column(Boolean, default=False)  # Whether to @here in the prompt
    questions = Column(JSON, nullable=False)  # List of question strings
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    responses = relationship("StandupResponse", back_populates="schedule", cascade="all, delete-orphan")

    def __repr__(self):
        return (
            f"<StandupSchedule(id={self.id}, channel={self.channel_id}, "
            f"time={self.schedule_time}, active={self.is_active})>"
        )


class StandupResponse(Base):
    """Model for user standup responses."""

    __tablename__ = "standup_responses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    schedule_id = Column(Integer, ForeignKey("standup_schedules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    channel_id = Column(String, nullable=False, index=True)
    thread_ts = Column(String, nullable=True)  # Timestamp for threaded messages
    answers = Column(JSON, nullable=False)  # Dict: {question: answer}
    submitted_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    schedule = relationship("StandupSchedule", back_populates="responses")

    def __repr__(self):
        return (
            f"<StandupResponse(id={self.id}, user={self.user_id}, "
            f"schedule={self.schedule_id}, submitted={self.submitted_at})>"
        )


class PTOSchedule(Base):
    """Model for user PTO/out-of-office schedules."""

    __tablename__ = "pto_schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String, nullable=False, index=True)
    user_name = Column(String, nullable=False)  # Cached for display
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False, index=True)
    note = Column(String, nullable=True)  # Optional note like "Vacation", "Sick leave"
    announcement_channels = Column(JSON, nullable=False)  # List of channel IDs ["C123", "C456"]
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return (
            f"<PTOSchedule(id={self.id}, user={self.user_name}, "
            f"dates={self.start_date} to {self.end_date})>"
        )
