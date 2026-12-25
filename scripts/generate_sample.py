"""生成可直接跑通 ETL 的示例 MTA 风格 CSV。

真实数据下载后，可用真实 CSV 替换 data/sample_ridership.csv。
"""

from pathlib import Path

import numpy as np
import pandas as pd

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "sample_ridership.csv"


def main():
    stations = [
        ("100", "Sample Station A", 40.7500, -73.9900),
        ("200", "Sample Station B", 40.7600, -73.9800),
        ("300", "Sample Station C", 40.7700, -73.9700),
    ]

    timestamps = pd.date_range("2025-03-03", "2025-04-06 23:00", freq="h")
    rows = []
    rng = np.random.default_rng(42)

    for station_id, name, lat, lon in stations:
        base = {"100": 900, "200": 650, "300": 420}[station_id]
        for ts in timestamps:
            hour = ts.hour
            weekday = ts.weekday()

            commute_peak = 1.0
            if 7 <= hour <= 9 or 17 <= hour <= 19:
                commute_peak = 1.8
            if weekday >= 5:
                commute_peak *= 0.65

            total = max(20, int(base * commute_peak + rng.normal(0, 40)))

            # 模拟原始数据按支付方式拆成两行，验证 ETL 聚合逻辑。
            card = int(total * 0.72)
            cash = total - card

            for payment, riders in [("card", card), ("cash", cash)]:
                rows.append(
                    {
                        "station_complex_id": station_id,
                        "station_complex": name,
                        "transit_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                        "ridership": riders,
                        "payment_method": payment,
                        "latitude": lat,
                        "longitude": lon,
                    }
                )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUTPUT, index=False)
    print(f"已生成示例数据: {OUTPUT}")


if __name__ == "__main__":
    main()
