# Carnot Telematics Service

This is a professional, high-performance telematics API that cleans and processes tractor device telemetry data to serve usage statistics via a REST endpoint.

---

## Technical Stack
- **Language**: Python 3.14+
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (modern, high-performance, self-documenting REST API framework)
- **Runtime & Package Manager**: [uv](https://github.com/astral-sh/uv) (blazing fast Python environment manager by Astral)
- **Testing**: [pytest](https://docs.pytest.org/) and `httpx`

---

## Project Structure
```text
carnot_assignment/
├── app/
│   ├── main.py                 # FastAPI application & global exception handlers
│   ├── core/
│   │   ├── config.py           # Constants, thresholds, and file paths
│   │   ├── exceptions.py       # Custom domain exceptions (e.g. VehicleNotFoundError)
│   │   └── logging.py          # Structured standard logger setup
│   ├── services/
│   │   └── data_processor.py   # Telemetry cleaning, sorting, and calculation logic
│   └── api/
│       ├── schemas.py          # Pydantic validation & OpenAPI model schemas
│       └── routes.py           # GET /vehicles/{device_id}/usage router
├── tests/
│   ├── test_processor.py       # Unit tests for odometer calculations & outlier filter
│   └── test_api.py             # Integration tests for FastAPI endpoints
├── pings.csv                   # Telemetry data source
├── vehicles.csv                # Vehicle master data source
├── requirements.txt            # Package dependencies
└── README.md                   # Setup instructions and architectural overview
```

---

## Setup & Running the Service

The project uses `uv` for local execution, ensuring a self-contained, reproducible virtual environment.

### 1. Prerequisite: Install `uv`
If you don't have `uv` installed, run:
- **Windows (PowerShell)**:
  ```powershell
  irm https://astral.sh/uv/install.ps1 | iex
  ```
- **macOS / Linux**:
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

### 2. Create Virtual Environment & Install Dependencies
Run the following from the root directory:
```bash
# Create a virtual environment (.venv)
uv venv

# Install dependencies in the environment
uv pip install -r requirements.txt
```

### 3. Run the API Server
Start the development server with hot-reload enabled:
```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Once started, the interactive API documentation (Swagger UI) is available at:
- **Swagger Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Alternate docs**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## Running the Automated Test Suite

We use `pytest` to test date-parsing edge cases, sentinel filtering, resets, and endpoint responses. Run:
```bash
uv run pytest
```

---

## Data Issues Identified & Clean-up Decisions

We scanned both CSV files and identified key telemetry anomalies:

1. **Odometer Sentinel Errors**: 
   - `9999999.0` represents sensor fault (84 occurrences).
   - `-1.0` represents missing/error values (88 occurrences).
   - `0.0` represents transient device reboot sensor anomalies (130 occurrences) since valid odometer readings start at `189.4` km. Counting these drops as resets followed by jumps back to the real odometer level artificially bloats travel distance.
   - *Cleaning Call*: Filtered out any odometer values $\le 0.0$ or equal to `9999999.0` (along with empty strings).
2. **Inconsistent Timestamp Formats**:
   - Telemetry timestamps were written in multiple formats (e.g., ISO-8601, slash-delimited `DD/MM/YYYY`, dash-delimited with textual months like `15-May-2026`).
   - *Cleaning Call*: Created a parser that attempts sequential match-and-parse against four distinct format masks.
3. **Duplicate Vehicle Metadata**:
   - `D2006` is duplicate in the master list with conflicting regions (`Kolhapur` vs `Solapur`).
   - *Cleaning Call*: Preserved the first metadata row encountered and logged a warning for the duplicate.
4. **Unregistered Telemetry**:
   - Device IDs `D9001` and `D9002` sent telematics pings but do not exist in `vehicles.csv`.
   - *Cleaning Call*: Returning a clean `404 Not Found` for these devices during query, as the master vehicle registration record is the source of truth.

---


## Use of AI Tools
During development, AI was used to:
1. Generate exploration scripts to scan the CSV files and locate outliers and timestamp format variants.
2. Formulate standard pytest configurations to mock lifespans in FastAPI integration tests.
3. Accelerate the boilerplate implementation of the modular project layout.
