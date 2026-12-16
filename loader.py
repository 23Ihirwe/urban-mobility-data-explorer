"""Stream, clean, enrich, and load the official Kaggle train.csv archive."""
from __future__ import annotations

import argparse
import csv
import json
import math
import sqlite3
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "database" / "mobility.sqlite3"
SCHEMA_PATH = ROOT / "database" / "schema.sql"
NYC = (-75.0, -72.0, 40.0, 42.0)  # broad sanity envelope; not a borough boundary
EXPECTED = {"id", "vendor_id", "pickup_datetime", "dropoff_datetime", "passenger_count",
            "pickup_longitude", "pickup_latitude", "dropoff_longitude", "dropoff_latitude",
            "store_and_fwd_flag", "trip_duration"}


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance between two WGS84 points (Earth radius 6371.0088 km)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 6371.0088 * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def transform(row: dict[str, str]) -> tuple | tuple[None, str]:
    """Return a normalized database tuple or a reason the row was excluded."""
    try:
        if not row.get("id"):
            return None, "missing_id"
        vendor = int(row["vendor_id"])
        passengers = int(row["passenger_count"])
        duration = int(row["trip_duration"])
        pickup = datetime.strptime(row["pickup_datetime"], "%Y-%m-%d %H:%M:%S")
        dropoff = datetime.strptime(row["dropoff_datetime"], "%Y-%m-%d %H:%M:%S")
        coords = [float(row[k]) for k in ("pickup_longitude", "pickup_latitude", "dropoff_longitude", "dropoff_latitude")]
        flag = row["store_and_fwd_flag"]
    except (KeyError, TypeError, ValueError, OverflowError):
        return None, "missing_or_malformed_field"
    if vendor not in (1, 2): return None, "invalid_vendor"
    if not 1 <= passengers <= 6: return None, "invalid_passenger_count"
    if duration <= 0: return None, "nonpositive_duration"
    if dropoff < pickup: return None, "dropoff_before_pickup"
    if abs((dropoff - pickup).total_seconds() - duration) > 2: return None, "timestamp_duration_mismatch"
    if flag not in ("Y", "N"): return None, "invalid_store_and_fwd_flag"
    lon1, lat1, lon2, lat2 = coords
    if not all(math.isfinite(v) for v in coords): return None, "nonfinite_coordinate"
    if not (-180 <= lon1 <= 180 and -180 <= lon2 <= 180 and -90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        return None, "coordinate_out_of_world_bounds"
    west, east, south, north = NYC
    if not (west <= lon1 <= east and west <= lon2 <= east and south <= lat1 <= north and south <= lat2 <= north):
        return None, "outside_broad_nyc_envelope"
    distance = haversine_km(lon1, lat1, lon2, lat2)
    speed = distance / (duration / 3600)
    # Preserve plausible-but-suspicious trips for inspection instead of silently dropping them.
    return (row["id"], vendor, pickup.isoformat(sep=" "), dropoff.isoformat(sep=" "), pickup.hour,
            pickup.weekday(), passengers, lon1, lat1, lon2, lat2, flag, duration, distance, speed), None


def load(zip_path: Path, db_path: Path = DB_PATH, batch_size: int = 5000) -> dict:
    if not zip_path.is_file():
        raise FileNotFoundError(f"Archive not found: {zip_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rejects = Counter()
    suspicious = Counter()
    inserted = duplicates = 0
    batch = []
    with zipfile.ZipFile(zip_path) as archive:
        csv_names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if not csv_names: raise ValueError("ZIP contains no CSV file")
        with archive.open(csv_names[0]) as raw, raw:
            import io
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            if not reader.fieldnames or set(reader.fieldnames) != EXPECTED:
                raise ValueError(f"Unexpected dataset columns: {reader.fieldnames}")
            con = sqlite3.connect(db_path)
            try:
                con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
                con.execute("DELETE FROM trips")
                con.commit()
                for row in reader:
                    result, reason = transform(row)
                    if reason:
                        rejects[reason] += 1
                        continue
                    if result[-1] > 120 or result[-2] > 100:
                        suspicious["estimated_speed_over_120_kmh_or_distance_over_100_km"] += 1
                    if result[-3] > 4 * 60 * 60:
                        suspicious["duration_over_4_hours"] += 1
                    batch.append(result)
                    if len(batch) >= batch_size:
                        before = con.total_changes
                        con.executemany("INSERT OR IGNORE INTO trips VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", batch)
                        inserted += con.total_changes - before
                        duplicates += len(batch) - (con.total_changes - before)
                        con.commit(); batch.clear()
                if batch:
                    before = con.total_changes
                    con.executemany("INSERT OR IGNORE INTO trips VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", batch)
                    inserted += con.total_changes - before
                    duplicates += len(batch) - (con.total_changes - before)
                    con.commit()
                build_rollups(con)
            finally:
                con.close()
    report_db = str(db_path.relative_to(ROOT)) if db_path.is_relative_to(ROOT) else str(db_path)
    report = {"archive": zip_path.name, "database": report_db, "inserted": inserted,
              "duplicate_ids": duplicates, "excluded_by_reason": dict(rejects),
              "suspicious_kept_by_reason": dict(suspicious)}
    log_path = ROOT / "data" / "load_report.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def build_rollups(con: sqlite3.Connection) -> None:
    """Refresh summary tables used by the unfiltered dashboard."""
    con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    con.execute("DELETE FROM dashboard_summary")
    con.execute("""INSERT INTO dashboard_summary
        SELECT 1, COUNT(*), AVG(trip_duration_seconds), AVG(straight_line_distance_km),
        AVG(estimated_speed_kmh), MIN(pickup_datetime), MAX(pickup_datetime) FROM trips""")
    con.execute("DELETE FROM hourly_summary")
    con.execute("INSERT INTO hourly_summary SELECT pickup_hour, COUNT(*), AVG(trip_duration_seconds) FROM trips GROUP BY pickup_hour")
    con.execute("DELETE FROM weekday_summary")
    con.execute("INSERT INTO weekday_summary SELECT pickup_weekday, COUNT(*), AVG(trip_duration_seconds) FROM trips GROUP BY pickup_weekday")
    con.execute("DELETE FROM hotspot_summary")
    con.execute("""INSERT INTO hotspot_summary
        SELECT CAST((pickup_longitude + 75.0) / 0.01 AS INTEGER),
        CAST((pickup_latitude - 40.0) / 0.01 AS INTEGER), COUNT(*), AVG(trip_duration_seconds),
        AVG(pickup_longitude), AVG(pickup_latitude) FROM trips GROUP BY 1,2""")
    con.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="Path to official train.zip")
    parser.add_argument("--db", type=Path, default=DB_PATH)
    args = parser.parse_args()
    print(json.dumps(load(args.zip, args.db), indent=2))

