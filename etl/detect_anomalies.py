"""使用季节性朴素残差 + EWMA 做网络级客流异常检测。

这是简历项目中的可选增强模块。运行前请先执行 load_ridership.py。
"""

import logging

import pandas as pd
from sqlalchemy import text

from app.db import Base, SessionLocal, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("anomaly-detection")

LAMBDA = 0.2
SIGMA_RATIO = 2.5
CALIBRATION_RATIO = 0.7


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        df = pd.read_sql(
            text(
                """
                SELECT ts, SUM(entries) AS entries
                FROM ridership_hourly
                GROUP BY ts
                ORDER BY ts
                """
            ),
            engine,
        )

        if len(df) < 24 * 30:
            raise ValueError("数据过少，至少需要约 30 天小时数据才能计算 168 小时季节性滞后。")

        df["ts"] = pd.to_datetime(df["ts"])
        df = df.set_index("ts").asfreq("h", fill_value=0)
        df["seasonal_naive"] = df["entries"].shift(168)
        df["residual"] = df["entries"] - df["seasonal_naive"]
        df = df.dropna(subset=["residual"]).reset_index()

        split = int(len(df) * CALIBRATION_RATIO)
        sigma = df.loc[:split, "residual"].std()

        ewma = []
        current = 0.0
        for residual in df["residual"]:
            current = LAMBDA * residual + (1 - LAMBDA) * current
            ewma.append(current)

        df["ewma_value"] = ewma
        df["is_flagged"] = df["ewma_value"].abs() > SIGMA_RATIO * sigma

        result = pd.DataFrame(
            {
                "station_id": None,
                "ts": df["ts"],
                "residual": df["residual"].round(2),
                "ewma_value": df["ewma_value"].round(2),
                "is_flagged": df["is_flagged"].astype(int),
            }
        )

        db.execute(text("DELETE FROM anomaly_hourly"))
        db.commit()

        result.to_sql(
            "anomaly_hourly",
            con=engine,
            if_exists="append",
            index=False,
            chunksize=5000,
        )
        db.commit()

        flagged = int(result["is_flagged"].sum())
        logger.info("异常检测完成：sigma=%.2f，标记 %s 个小时", sigma, flagged)
    except Exception:
        db.rollback()
        logger.exception("异常检测失败")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
