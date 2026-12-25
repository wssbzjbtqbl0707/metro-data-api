CREATE DATABASE IF NOT EXISTS metro
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE metro;

CREATE TABLE IF NOT EXISTS station (
  station_id VARCHAR(64) NOT NULL PRIMARY KEY,
  station_name VARCHAR(255) NULL,
  latitude DECIMAL(10, 6) NULL,
  longitude DECIMAL(10, 6) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ridership_hourly (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  station_id VARCHAR(64) NOT NULL,
  ts DATETIME NOT NULL,
  entries INT NOT NULL DEFAULT 0,
  year SMALLINT NOT NULL,
  month TINYINT NOT NULL,
  day DATE NOT NULL,
  hour TINYINT NOT NULL,
  weekday TINYINT NOT NULL,
  is_weekend TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_station_hour (station_id, ts),
  KEY idx_station_ts (station_id, ts),
  KEY idx_ts (ts),
  KEY idx_day_station (day, station_id),
  CONSTRAINT fk_hourly_station FOREIGN KEY (station_id)
    REFERENCES station(station_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ridership_daily (
  station_id VARCHAR(64) NOT NULL,
  day DATE NOT NULL,
  total_entries INT NOT NULL DEFAULT 0,
  avg_hourly_entries DECIMAL(12, 2) NOT NULL DEFAULT 0,
  peak_hour TINYINT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (station_id, day),
  KEY idx_day (day),
  CONSTRAINT fk_daily_station FOREIGN KEY (station_id)
    REFERENCES station(station_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS anomaly_hourly (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  station_id VARCHAR(64) NULL,
  ts DATETIME NOT NULL,
  residual DECIMAL(14, 2) NOT NULL,
  ewma_value DECIMAL(14, 2) NOT NULL,
  is_flagged TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_anomaly_ts (ts),
  KEY idx_anomaly_station_ts (station_id, ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
