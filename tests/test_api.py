from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import RidershipHourly, Station


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    db.add(Station(station_id="100", station_name="Test Station"))
    db.add_all(
        [
            RidershipHourly(
                station_id="100",
                ts=datetime(2025, 3, 3, 8, 0),
                entries=1200,
                year=2025,
                month=3,
                day=datetime(2025, 3, 3).date(),
                hour=8,
                weekday=0,
                is_weekend=False,
            ),
            RidershipHourly(
                station_id="100",
                ts=datetime(2025, 3, 3, 9, 0),
                entries=900,
                year=2025,
                month=3,
                day=datetime(2025, 3, 3).date(),
                hour=9,
                weekday=0,
                is_weekend=False,
            ),
        ]
    )
    db.commit()
    db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_hourly_query(client):
    response = client.get(
        "/ridership/hourly",
        params={"station_id": "100", "page_size": 10},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2


def test_daily_aggregation(client):
    response = client.get(
        "/ridership/daily",
        params={"station_id": "100", "start": "2025-03-03", "end": "2025-03-03"},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["total_entries"] == 2100


def test_peak_ranking(client):
    response = client.get(
        "/rankings/peak-hours",
        params={
            "start": "2025-03-03T00:00:00",
            "end": "2025-03-04T00:00:00",
        },
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert items[0]["entries"] == 1200
