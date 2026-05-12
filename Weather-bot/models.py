from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import DateTime, Integer, Float, String
from datetime import datetime

class Base(AsyncAttrs, DeclarativeBase):
    pass

class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int]
    lat: Mapped[float] = mapped_column(Float, index=True)
    lng: Mapped[float] = mapped_column(Float, index=True)
    address: Mapped[str] = mapped_column(String, nullable=True)
    title: Mapped[str]
    description: Mapped[str] = mapped_column(String, nullable=True)
    event_time: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
