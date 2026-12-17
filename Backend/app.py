"""Flask API and static dashboard for the NYC Taxi Trip Duration dataset."""
from __future__ import annotations
# receives requests from the dashboard, queris the SQLite database, and returns JSON responses. The API supports filtering, sorting, and pagination.
from contextlib import contextmanager
import sqlite3
from pathlib import Path
from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "database" / "mobility.sqlite3"
app = Flask(__name__, static_folder=str(ROOT / "frontend"), static_url_path="/static")


@contextmanager
def connection():
    if not DB_PATH.exists():
        raise FileNotFoundError("Database is missing. Run: python loader.py path/to/train.zip")
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


def filters():
    clauses, args = [], []
    start, end = request.args.get("start"), request.args.get("end")
    if start:
        clauses.append("pickup_datetime >= ?"); args.append(start + " 00:00:00" if len(start) == 10 else start)
    if end:
        clauses.append("pickup_datetime <= ?"); args.append(end + " 23:59:59" if len(end) == 10 else end)
    for name, column, low, high in (("hour", "pickup_hour", 0, 23), ("vendor", "vendor_id", 1, 2),
                                    ("passengers", "passenger_count", 1, 6)):
        value = request.args.get(name)
        if value not in (None, "", "all"):
            try: value = int(value)
            except ValueError: raise ValueError(f"{name} must be an integer")
            if not low <= value <= high: raise ValueError(f"{name} must be between {low} and {high}")
            clauses.append(f"{column} = ?"); args.append(value)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), args


def custom_top_k(records, k):
    """Keep the k largest (key, count) records with a hand-built min-heap.

    O(n log k) time and O(k) space; ties are ordered deterministically by key.
    No built-in sorting, heap, Counter, or dataframe ranking is used.
    """
    heap = []
    def less(a, b): return (a[1], a[0]) < (b[1], b[0])
    for item in records:
        if len(heap) < k:
            heap.append(item); i = len(heap) - 1
            while i:
                p = (i - 1) // 2
                if not less(heap[i], heap[p]): break
                heap[i], heap[p] = heap[p], heap[i]; i = p
        elif less(heap[0], item):
            heap[0] = item; i = 0
            while 2 * i + 1 < len(heap):
                child = 2 * i + 1
                if child + 1 < len(heap) and less(heap[child + 1], heap[child]): child += 1
                if not less(heap[child], heap[i]): break
                heap[i], heap[child] = heap[child], heap[i]; i = child
    # Heap content is small. Repeatedly extract-min, then reverse manually.
    out = []
    while heap:
        out.append(heap[0]); last = heap.pop()
        if heap:
            heap[0] = last; i = 0
            while 2 * i + 1 < len(heap):
                child = 2 * i + 1
                if child + 1 < len(heap) and less(heap[child + 1], heap[child]): child += 1
                if not less(heap[child], heap[i]): break
                heap[i], heap[child] = heap[child], heap[i]; i = child
    left, right = 0, len(out) - 1
    while left < right:
        out[left], out[right] = out[right], out[left]
        left += 1; right -= 1
    return out


@app.errorhandler(FileNotFoundError)
def missing_database(error): return jsonify({"error": str(error)}), 503


@app.errorhandler(ValueError)
def invalid_filter(error): return jsonify({"error": str(error)}), 400


@app.get("/")
def index(): return app.send_static_file("index.html")


@app.get("/api/summary")
def summary():
    where, args = filters()
    with connection() as con:
        if not where:
            row = con.execute("""SELECT trip_count n, avg_duration, avg_distance,
                avg_speed, first_trip, last_trip FROM dashboard_summary WHERE singleton=1""").fetchone()
        else:
            row = con.execute(f"""SELECT COUNT(*) n, AVG(trip_duration_seconds) avg_duration,
            AVG(straight_line_distance_km) avg_distance, AVG(estimated_speed_kmh) avg_speed,
            MIN(pickup_datetime) first_trip, MAX(pickup_datetime) last_trip
            FROM trips{where}""", args).fetchone()
    return jsonify(dict(row))


@app.get("/api/hourly")
def hourly():
    where, args = filters()
    with connection() as con:
        if not where:
            rows = con.execute("SELECT pickup_hour hour, trip_count trips, avg_duration FROM hourly_summary ORDER BY pickup_hour")
        else:
            rows = con.execute(f"SELECT pickup_hour hour, COUNT(*) trips, AVG(trip_duration_seconds) avg_duration FROM trips{where} GROUP BY pickup_hour ORDER BY pickup_hour", args)
        data = {int(r["hour"]): {"trips": r["trips"], "avg_duration": r["avg_duration"]} for r in rows}
    return jsonify([{"hour": h, **data.get(h, {"trips": 0, "avg_duration": None})} for h in range(24)])


@app.get("/api/weekday")
def weekday():
    where, args = filters()
    with connection() as con:
        if not where:
            rows = con.execute("SELECT pickup_weekday weekday, trip_count trips, avg_duration FROM weekday_summary ORDER BY pickup_weekday")
        else:
            rows = con.execute(f"SELECT pickup_weekday weekday, COUNT(*) trips, AVG(trip_duration_seconds) avg_duration FROM trips{where} GROUP BY pickup_weekday ORDER BY pickup_weekday", args)
        data = {int(r["weekday"]): {"trips": r["trips"], "avg_duration": r["avg_duration"]} for r in rows}
    return jsonify([{"weekday": d, **data.get(d, {"trips": 0, "avg_duration": None})} for d in range(7)])


@app.get("/api/hotspots")
def hotspots():
    where, args = filters()
    try: k = max(1, min(30, int(request.args.get("limit", "12"))))
    except ValueError: raise ValueError("limit must be an integer")
    # Approximate ~1 km grid cells. Top-k selection is implemented in custom code above.
    sql = f"""SELECT CAST((pickup_longitude + 75.0) / 0.01 AS INTEGER) gx,
        CAST((pickup_latitude - 40.0) / 0.01 AS INTEGER) gy, COUNT(*) trips,
        AVG(trip_duration_seconds) avg_duration,
        AVG(pickup_longitude) longitude, AVG(pickup_latitude) latitude
        FROM trips{where} GROUP BY gx, gy"""
    with connection() as con:
        if not where:
            rows = [dict(r) for r in con.execute("SELECT grid_x gx, grid_y gy, trip_count trips, avg_duration, longitude, latitude FROM hotspot_summary")]
        else:
            rows = [dict(r) for r in con.execute(sql, args)]
    selected = custom_top_k([((r["gx"], r["gy"]), r["trips"], r) for r in rows], k)
    return jsonify([{"longitude": x[2]["longitude"], "latitude": x[2]["latitude"],
                     "trips": x[1], "avg_duration": x[2]["avg_duration"]} for x in selected])


@app.get("/api/trips")
def trips():
    where, args = filters()
    try:
        limit = max(1, min(100, int(request.args.get("limit", "25"))))
        offset = max(0, int(request.args.get("offset", "0")))
    except ValueError: raise ValueError("limit and offset must be integers")
    allowed = {"pickup_datetime", "trip_duration_seconds", "straight_line_distance_km", "estimated_speed_kmh", "passenger_count"}
    order = request.args.get("sort", "pickup_datetime")
    if order not in allowed: raise ValueError("unsupported sort field")
    direction = "ASC" if request.args.get("direction", "desc").lower() == "asc" else "DESC"
    with connection() as con:
        rows = con.execute(f"SELECT id, vendor_id, pickup_datetime, dropoff_datetime, passenger_count, pickup_latitude, pickup_longitude, dropoff_latitude, dropoff_longitude, trip_duration_seconds, straight_line_distance_km, estimated_speed_kmh FROM trips{where} ORDER BY {order} {direction} LIMIT ? OFFSET ?", [*args, limit, offset])
        return jsonify([dict(r) for r in rows])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

