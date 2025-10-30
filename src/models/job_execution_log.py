"""Job execution tracking models."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from src.database import Base


class JobExecutionLog(Base):
    """
    Tracks job executions to prevent duplicate firing.

    Critical for reliability - ensures jobs fire exactly once per day
    even if scheduler checks multiple times in the same minute.
    """

    __tablename__ = "job_execution_log"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(
        Integer,
        ForeignKey("standup_schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_date = Column(
        String, nullable=False
    )  # "2025-10-15" (in schedule's timezone)
    executed_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    schedule = relationship("StandupSchedule", back_populates="executions")

    # Unique constraint - one execution per schedule per day
    __table_args__ = (
        UniqueConstraint("schedule_id", "execution_date", name="uq_schedule_date"),
        Index("idx_execution_lookup", "schedule_id", "execution_date"),
    )

    def __repr__(self):
        return f"<JobExecutionLog(id={self.id}, schedule_id={self.schedule_id}, date={self.execution_date})>"


class PTOExecutionLog(Base):
    """Tracks daily PTO announcement executions."""

    __tablename__ = "pto_execution_log"

    id = Column(Integer, primary_key=True)
    execution_date = Column(String, nullable=False, unique=True)  # "2025-10-15"
    executed_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<PTOExecutionLog(id={self.id}, date={self.execution_date})>"
