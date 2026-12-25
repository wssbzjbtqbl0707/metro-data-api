import argparse
import logging
import os
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import text

from app.db import Base, SessionLocal, engine
from app.models import RidershipDaily, RidershipHourly, Station

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("ridership-etl")

COLUMN_CANDIDATES = {
    "station_id": ["station_complex_id", "station_id", "complex_id", "id"],
    "station_name": ["station_complex", "station_name", "name"],
    "ts": ["transit_timestamp", "timestamp", "datetime", "date_time"],
    "entries": ["ridership", "entries", "entry_count", "entry"],
    "latitude": ["latitude", "lat"],
    "longitude": ["longitude", "lon", "lng"],
}


def resolve_columns(df: pd.DataFrame) -> dict:
    normalized = {str(col).strip().lower(): col for col in df.columns}
    mapping = {}

    for target, candidates in COLUMN_CANDIDATES.items():
        for candidate in candidates:
            if candidate in normalized:
                mapping[target] = normalized[candidate]
                break

    missing = [key for key in ("station_id", "ts", "entries") if key not in mapping]
    if missing:
        raise ValueError(
            f"缺少必要列: {missing}。当前文件列为: {list(df.columns)}。"
            "请在 COLUMN_CANDIDATES 中补充真实列名。"
        )

    return mapping


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    mapping = resolve_columns(df)

    selected = pd.DataFrame()
    selected["station_id"] = df[mapping["station_id"]].astype(str).str.strip()
    selected["ts"] = pd.to_datetime(df[mapping["ts"]], errors="coerce")
    selected["entries"] = pd.to_numeric(
        df[mapping["entries"]], errors="coerce"
    ).fillna(0)

    if "station_name" in mapping:
        selected["station_name"] = (
            df[mapping["station_name"]].astype(str).str.strip()
        )
    else:
        selected["station_name"] = None

    if "latitude" in mapping:
        selected["latitude"] = pd.to_numeric(
            df[mapping["latitude"]], errors="coerce"
        )
    else:
        selected["latitude"] = None

    if "longitude" in mapping:
        selected["longitude"] = pd.to_numeric(
            df[mapping["longitude"]], errors="coerce"
        )
    else:
        selected["longitude"] = None

    invalid_time = selected["ts"].isna().sum()
    invalid_station = selected["station_id"].isna().sum()
    selected = selected.dropna(subset=["ts", "station_id"])

    logger.info("无效时间记录: %s；无效站点记录: %s", invalid_time, invalid_station)

    # MTA 原始数据可能按支付方式/票种拆成多行，先聚合到站点-小时粒度。
    hourly = (
        selected.groupby(
            ["station_id", "ts"],
            as_index=False,
        )
        .agg(
            entries=("entries", "sum"),
            station_name=("station_name", "first"),
            latitude=("latitude", "first"),
            longitude=("longitude", "first"),
        )
    )

    duplicate_count = hourly.duplicated(["station_id", "ts"]).sum()
    if duplicate_count:
        raise ValueError(f"聚合后仍存在 {duplicate_count} 条站点-小时重复数据")

    hourly["year"] = hourly["ts"].dt.year.astype(int)
    hourly["month"] = hourly["ts"].dt.month.astype(int)
    hourly["day"] = hourly["ts"].dt.date
    hourly["hour"] = hourly["ts"].dt.hour.astype(int)
    hourly["weekday"] = hourly["ts"].dt.weekday.astype(int)
    hourly["is_weekend"] = hourly["weekday"] >= 5

    stations = (
        hourly[
            ["station_id", "station_name", "latitude", "longitude"]
        ]
        .drop_duplicates("station_id")
        .copy()
    )

    daily = (
        hourly.groupby(["station_id", "day"], as_index=False)
        .agg(
            total_entries=("entries", "sum"),
            avg_hourly_entries=("entries", "mean"),
        )
    )
    peak_idx = hourly.groupby(["station_id", "day"])["entries"].idxmax()
    peak_hours = hourly.loc[peak_idx, ["station_id", "day", "hour"]].rename(
        columns={"hour": "peak_hour"}
    )
    daily = daily.merge(peak_hours, on=["station_id", "day"], how="left")
    daily["avg_hourly_entries"] = daily["avg_hourly_entries"].round(2)

    hourly_records = hourly[
        [
            "station_id",
            "ts",
            "entries",
            "year",
            "month",
            "day",
            "hour",
            "weekday",
            "is_weekend",
        ]
    ]

    logger.info(
        "转换完成：站点 %s 个，小时记录 %s 条，日汇总 %s 条",
        len(stations),
        len(hourly_records),
        len(daily),
    )
    return stations, hourly_records, daily


def replace_date_range(
    db,
    start_ts: datetime,
    end_ts: datetime,
    start_day,
    end_day,
):
    db.execute(
        text(
            "DELETE FROM ridership_hourly WHERE ts >= :start AND ts <= :end"
        ),
        {"start": start_ts, "end": end_ts},
    )
    db.execute(
        text(
            "DELETE FROM ridership_daily WHERE day >= :start AND day <= :end"
        ),
        {"start": start_day, "end": end_day},
    )


def load(stations: pd.DataFrame, hourly: pd.DataFrame, daily: pd.DataFrame):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        min_ts = hourly["ts"].min().to_pydatetime()
        max_ts = hourly["ts"].max().to_pydatetime()
        min_day = hourly["day"].min()
        max_day = hourly["day"].max()

        replace_date_range(db, min_ts, max_ts, min_day, max_day)

        for row in stations.itertuples(index=False):
            db.merge(
                Station(
                    station_id=row.station_id,
                    station_name=row.station_name,
                    latitude=row.latitude,
                    longitude=row.longitude,
                )
            )

        db.commit()

        hourly.to_sql(
            RidershipHourly.__tablename__,
            con=engine,
            if_exists="append",
            index=False,
            chunksize=5000,
        )
        daily.to_sql(
            RidershipDaily.__tablename__,
            con=engine,
            if_exists="append",
            index=False,
            chunksize=5000,
        )

        db.commit()

        hourly_count = db.execute(
            text("SELECT COUNT(*) FROM ridership_hourly")
        ).scalar()
        daily_count = db.execute(
            text("SELECT COUNT(*) FROM ridership_daily")
        ).scalar()

        logger.info(
            "写入完成：ridership_hourly=%s，ridership_daily=%s",
            hourly_count,
            daily_count,
        )
    except Exception:
        db.rollback()
        logger.exception("ETL 写入失败，已回滚")
        raise
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="加载 MTA 小时客流 CSV")
    parser.add_argument(
        "--file",
        default="data/ridership.csv",
        help="CSV 文件路径，例如 data/ridership_2024.csv",
    )
    args = parser.parse_args()

    if not os.path.exists(args.file):
        raise FileNotFoundError(f"找不到数据文件: {args.file}")

    logger.info("开始读取 %s", args.file)
    raw = pd.read_csv(args.file, low_memory=False)
    stations, hourly, daily = transform(raw)
    load(stations, hourly, daily)


if __name__ == "__main__":
    main()
