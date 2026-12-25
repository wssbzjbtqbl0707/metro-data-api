from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import Base, engine, get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Metro Ridership Data API",
    description="城市轨道交通客流数据查询服务：小时客流、日级汇总、高峰排名和异常记录。",
    version="0.1.0",
)


def to_jsonable(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def serialize_rows(result):
    columns = result.keys()
    return [
        {column: to_jsonable(value) for column, value in zip(columns, row)}
        for row in result.fetchall()
    ]


def validate_date_range(start: Optional[datetime], end: Optional[datetime]):
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="start 不能晚于 end")


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/stations")
def list_stations(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text(
            """
            SELECT station_id, station_name, latitude, longitude
            FROM station
            ORDER BY station_id
            LIMIT :limit
            """
        ),
        {"limit": limit},
    )
    return {"items": serialize_rows(result)}


@app.get("/ridership/hourly")
def hourly_ridership(
    station_id: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    validate_date_range(start, end)

    where = []
    params = {}

    if station_id:
        where.append("station_id = :station_id")
        params["station_id"] = station_id
    if start:
        where.append("ts >= :start")
        params["start"] = start
    if end:
        where.append("ts < :end")
        params["end"] = end

    where_sql = " WHERE " + " AND ".join(where) if where else ""

    total = db.execute(
        text(f"SELECT COUNT(*) FROM ridership_hourly{where_sql}"),
        params,
    ).scalar()

    params["limit"] = page_size
    params["offset"] = (page - 1) * page_size

    result = db.execute(
        text(
            f"""
            SELECT station_id, ts, entries, day, hour, weekday, is_weekend
            FROM ridership_hourly
            {where_sql}
            ORDER BY ts DESC, station_id
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    )

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": serialize_rows(result),
    }


@app.get("/ridership/daily")
def daily_ridership(
    station_id: Optional[str] = None,
    start: Optional[date] = None,
    end: Optional[date] = None,
    db: Session = Depends(get_db),
):
    validate_date_range(start, end)

    where = []
    params = {}

    if station_id:
        where.append("station_id = :station_id")
        params["station_id"] = station_id
    if start:
        where.append("day >= :start")
        params["start"] = start
    if end:
        where.append("day <= :end")
        params["end"] = end

    where_sql = " WHERE " + " AND ".join(where) if where else ""

    result = db.execute(
        text(
            f"""
            SELECT day,
                   SUM(entries) AS total_entries,
                   AVG(entries) AS avg_hourly_entries
            FROM ridership_hourly
            {where_sql}
            GROUP BY day
            ORDER BY day
            """
        ),
        params,
    )
    return {"items": serialize_rows(result)}


@app.get("/rankings/peak-hours")
def peak_hour_rankings(
    start: datetime,
    end: datetime,
    limit: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    validate_date_range(start, end)

    result = db.execute(
        text(
            """
            SELECT h.station_id,
                   s.station_name,
                   h.ts,
                   h.entries
            FROM ridership_hourly h
            LEFT JOIN station s ON s.station_id = h.station_id
            WHERE h.ts >= :start AND h.ts < :end
            ORDER BY h.entries DESC
            LIMIT :limit
            """
        ),
        {"start": start, "end": end, "limit": limit},
    )
    return {"items": serialize_rows(result)}


@app.get("/anomalies")
def list_anomalies(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    flagged_only: bool = True,
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    validate_date_range(start, end)

    where = []
    params = {"limit": limit}

    if start:
        where.append("ts >= :start")
        params["start"] = start
    if end:
        where.append("ts < :end")
        params["end"] = end
    if flagged_only:
        where.append("is_flagged = 1")

    where_sql = " WHERE " + " AND ".join(where) if where else ""

    result = db.execute(
        text(
            f"""
            SELECT station_id, ts, residual, ewma_value, is_flagged
            FROM anomaly_hourly
            {where_sql}
            ORDER BY ts DESC
            LIMIT :limit
            """
        ),
        params,
    )
    return {"items": serialize_rows(result)}
