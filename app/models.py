from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
)

from .db import Base


class Station(Base):
    __tablename__ = "station"

    station_id = Column(String(64), primary_key=True)
    station_name = Column(String(255))
    latitude = Column(Numeric(10, 6))
    longitude = Column(Numeric(10, 6))


class RidershipHourly(Base):
    __tablename__ = "ridership_hourly"
    __table_args__ = (
        UniqueConstraint("station_id", "ts", name="uq_station_hour"),
        Index("idx_station_ts", "station_id", "ts"),
        Index("idx_ts", "ts"),
        Index("idx_day_station", "day", "station_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    station_id = Column(String(64), ForeignKey("station.station_id"), nullable=False)
    ts = Column(DateTime, nullable=False)
    entries = Column(Integer, nullable=False, default=0)
    year = Column(SmallInteger, nullable=False)
    month = Column(SmallInteger, nullable=False)
    day = Column(Date, nullable=False)
    hour = Column(SmallInteger, nullable=False)
    weekday = Column(SmallInteger, nullable=False)
    is_weekend = Column(Boolean, nullable=False, default=False)


class RidershipDaily(Base):
    __tablename__ = "ridership_daily"
    __table_args__ = (
        Index("idx_day", "day"),
    )

    station_id = Column(
        String(64), ForeignKey("station.station_id"), primary_key=True
    )
    day = Column(Date, primary_key=True)
    total_entries = Column(Integer, nullable=False, default=0)
    avg_hourly_entries = Column(Numeric(12, 2), nullable=False, default=0)
    peak_hour = Column(SmallInteger)


class AnomalyHourly(Base):
    __tablename__ = "anomaly_hourly"
    __table_args__ = (
        Index("idx_anomaly_ts", "ts"),
        Index("idx_anomaly_station_ts", "station_id", "ts"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    station_id = Column(String(64))
    ts = Column(DateTime, nullable=False)
    residual = Column(Numeric(14, 2), nullable=False)
    ewma_value = Column(Numeric(14, 2), nullable=False)
    is_flagged = Column(Boolean, nullable=False, default=False)
