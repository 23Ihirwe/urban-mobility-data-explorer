# Urban Mobility Data Explorer

A full-stack web application built to clean, store, query, and visualize New York City taxi trip records from the official Kaggle NYC Taxi Trip Duration dataset (`train.zip`). The project combines a streaming ETL pipeline, a normalized SQLite database, a Flask REST API, and an interactive dashboard to analyze urban transit patterns.

> **Dataset Context:** The official dataset provides 11 trip-level attributes (pickup/dropoff timestamps, coordinates, trip duration, passenger count, vendor ID, and store-and-forward flag). Because fare, tip, payment, and road-distance fields are omitted from this raw dataset, spatial distance and travel speed are calculated as derived features during ingestion.

---

## Table of Contents

1. [System Architecture & Database Design](#system-architecture--database-design)
2. [Project Directory Structure](#project-directory-structure)
3. [Key Features & Analytical Capabilities](#key-features--analytical-capabilities)
4. [Custom Algorithm & Data Structure](#custom-algorithm--data-structure)
5. [Prerequisites & Environment Setup](#prerequisites--environment-setup)
6. [Data Ingestion & Cleaning Pipeline (ETL)](#data-ingestion--cleaning-pipeline-etl)
7. [Running the Application (Backend & Frontend)](#running-the-application-backend--frontend)
8. [API Reference](#api-reference)
9. [Deliverables, Report & Participation Sheet](#deliverables-report--participation-sheet)
10. [Team Roles & Coding Contributions](#team-roles--coding-contributions)

---

## System Architecture & Database Design

The application uses a decoupled three-tier architecture that separates data ingestion, relational storage, API serving, and client-side visualization.

### Architecture Flow

```mermaid
flowchart LR
  A[raw/train.zip] --> B[Backend/loader.py]
  B --> C[(database/mobility.sqlite3)]
  C <--> D[Backend/app.py Flask API]
  D <--> E[frontend HTML CSS JavaScript]
  B --> F[data/load_report.json]
```

### Database Schema & Optimization (`database/schema.sql`)
* **Normalized Relational Storage:** Enforces strict data types, primary/foreign keys, and domain check constraints (valid passenger counts, non-negative durations, and NYC bounding-box coordinates).
* **Indexing Strategy:** Uses indexes on pickup timestamps, hours, weekdays, and vendor IDs for low-latency filtering across large record counts.
* **Summary Rollups:** Precomputes rollup tables to accelerate unfiltered dashboard KPIs while supporting dynamic SQL queries for multi-filter exploration.

---

## Project Directory Structure

```text
urban-mobility-data-explorer/
├── Backend/                        # Python backend services & ETL scripts
│   ├── app.py                      # Flask REST API & custom binary min-heap hotspot engine
│   ├── loader.py                   # Streaming CSV parser, cleaner, feature engineer & DB loader
│   └── build_report.py             # Automated technical report generator
├── database/                       # Relational database schema & storage
│   ├── schema.sql                  # SQLite DDL: tables, integrity constraints, indexes & rollups
│   └── mobility.sqlite3            # Local SQLite database (auto-generated, excluded from Git)
├── data/                           # Data quality logs & audit outputs
│   └── load_report.json            # Log of excluded, cleaned, and flagged anomaly records
├── raw/                            # Raw dataset directory (excluded from Git)
│   └── train.zip                   # Official Kaggle NYC Taxi Trip archive
├── frontend/                       # Interactive client-side web dashboard
│   ├── index.html                  # Semantic dashboard layout & filter controls
│   ├── styles.css                  # Responsive CSS layout, cards & table styling
│   └── app.js                      # Fetch API integration, state filters & Chart.js visuals
├── docs/                           # Project documentation & GitHub Pages report assets
│   ├── index.html                  # Formatted load report & documentation view
│   └── technical-report-draft.pdf  # 2–3 page technical report (framing, DSA, insights)
├── requirements.txt                # Pinned Python dependencies
├── .gitignore                      # Excludes raw archives, virtual environments, and local DBs
└── README.md                       # Complete setup, architecture, and usage guide
```

---

## Key Features & Analytical Capabilities

### 1. Streaming Data Cleaning & Feature Engineering (`Backend/loader.py`)
* **Transparent Data Cleaning:** Streams CSV records directly from `raw/train.zip`. Excludes malformed rows, invalid vendor or passenger values, non-positive durations, drop-offs before pickups, timestamp-duration mismatches over 2 seconds, impossible coordinates, and points outside the NYC envelope.
* **Outlier Flagging:** Retains and flags extreme records (estimated speed > 120 km/h, straight-line distance > 100 km, or duration > 4 hours) for anomaly inspection.
* **Derived Features:**
  1. `pickup_hour` (0–23) — Tracks hourly commuter and nightlife demand patterns.
  2. `pickup_weekday` (Monday–Sunday) — Separates business-day transit from weekend travel.
  3. `haversine_distance_km` — Computes straight-line distance between pickup and drop-off points.
  4. `estimated_speed_kmh` — Derives average trip velocity (`distance / duration`) to evaluate urban congestion.
* **Audit Logging:** Saves exact processed, excluded, and flagged row counts in `data/load_report.json`.

### 2. Interactive Frontend Dashboard (`frontend/`)
* **KPI Summary Cards:** Displays total trips, cumulative duration, total passengers, and average trip duration.
* **Dynamic Filtering & Sorting:** Filter by date range, pickup hour, passenger count, and vendor ID, alongside sortable paginated trip records.
* **Data Visualizations:** Interactive hourly demand curves, weekday distribution charts, and top pickup hotspot rankings.

---

## Custom Algorithm & Data Structure

To rank high-density pickup grid cells without built-in sorting or heap libraries (`heapq`, `Counter`, or `sort_values`), `Backend/app.py` implements a **custom Binary Min-Heap** from scratch:

* **Purpose:** Tracks the top-$k$ spatial pickup grid cells across $n$ trip records.
* **Time Complexity:** $\mathcal{O}(n \log k)$ — Compares each cell's trip count against the root of a size-$k$ min-heap, performing at most $\mathcal{O}(\log k)$ swaps per update.
* **Space Complexity:** $\mathcal{O}(k)$ auxiliary heap memory, avoiding full sorting of all grid cells.

---

## Prerequisites & Environment Setup

* **Python:** Version **3.10** or higher
* **Browser:** Modern web browser (Chrome, Firefox, Edge, or Safari)
* **Dataset:** Official Kaggle NYC Taxi Trip `train.zip`

### 1. Clone the Repository
```bash
git clone https://github.com/23Ihirwe/urban-mobility-data-explorer.git
cd urban-mobility-data-explorer
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```
*(If PowerShell blocks script activation, run `.\.venv\Scripts\python.exe` directly in place of `python`.)*

**macOS / Linux (Bash/Zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

## Data Ingestion & Cleaning Pipeline (ETL)

1. Place the official Kaggle `train.zip` file inside `raw/train.zip`.
2. Run the streaming loader script to create `database/mobility.sqlite3` from `database/schema.sql` and populate cleaned trip records:

**Windows (PowerShell):**
```powershell
python Backend\loader.py raw\train.zip
```

**macOS / Linux:**
```bash
python Backend/loader.py raw/train.zip
```

---

## Running the Application (Backend & Frontend)

### Step 1: Launch the Flask Backend API
From the project root directory (with your virtual environment active), run:

**Windows (PowerShell):**
```powershell
python Backend\app.py
```

**macOS / Linux:**
```bash
python Backend/app.py
```

The server starts at **`http://127.0.0.1:5000`**. Keep this terminal window running while using the dashboard.

### Step 2: Launch the Frontend Dashboard
* **Option A (Served via Flask):** Open **`http://127.0.0.1:5000`** in your browser.
* **Option B (Standalone Static Server):** To serve `frontend/` separately, run:
  ```bash
  cd frontend
  python -m http.server 8080
  ```
  Then open **`http://localhost:8080`** in your browser.

### Optional: Rebuild the Technical Report Draft
```bash
python Backend/build_report.py
```

---

## API Reference

* `GET /api/summary` — Returns overall KPI metrics (total trips, duration, passengers, averages) with optional date, hour, passenger, and vendor filters.
* `GET /api/hourly` — Returns trip counts and average durations grouped by pickup hour (0–23).
* `GET /api/weekday` — Returns trip volume across days of the week.
* `GET /api/hotspots` — Returns top-$k$ pickup grid cells ranked by the custom binary min-heap.
* `GET /api/trips` — Returns paginated, filterable, and sortable trip-level records.

---

## Deliverables, Report & Participation Sheet

* **GitHub Repository:** [23Ihirwe/urban-mobility-data-explorer](https://github.com/23Ihirwe/urban-mobility-data-explorer)
---

## Team Participation Sheet & Contributions

* **Team Participation Sheet:** [View Summative Participation Sheet](https://docs.google.com/spreadsheets/d/1hYpSYK7ohvLWT8jiB_KXSbkDyVC81I7fPHaUXkD5_WA/edit?gid=0#gid=0)

### Team Roles & Coding Responsibilities
* **Hildegardine Ihirwe** (`h.ihirwe@alustudent.com` | `@23Ihirwe`) — *Frontend Dashboard Development*: Built the interactive web dashboard (`frontend/`), dynamic API visualizations, and multi-parameter filtering/sorting controls.
* **Patience Okyere Agyapong** (`p.okyereagy@alustudent.com` | `@paokyereagy`) — *Backend Development & API Integration*: Implemented Flask REST endpoints (`Backend/app.py`), custom min-heap logic, and backend-to-frontend data integration.
* **Rebecca Adhiambo** (`r.adhiamboo@alustudent.com`) — *Database Design, Implementation & Packaging*: Designed the normalized relational schema (`database/schema.sql`), indexing, database loading scripts, and final ZIP packaging.
* **Divinefavour Joseph** (`d.oluwadami@alustudent.com`) — *Data Processing & Cleaning*: Built the streaming ETL cleaning pipeline (`Backend/loader.py`), timestamp/coordinate normalization, derived features, and `data/load_report.json` anomaly logging.
* **Jacinta Ngugi** (`j.ngugi@alustudent.com`) — *Documentation & Report Code*: Maintained `docs/` report formatting scripts/styles (`docs/index.html`, `Backend/build_report.py`) and documented cleaning rules and architecture.
