from pathlib import Path

# Base Directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# File Paths
VEHICLES_CSV_PATH = BASE_DIR / "docs" / "vehicles.csv"
PINGS_CSV_PATH = BASE_DIR / "docs" / "pings.csv"

# Odometer Data Cleaning Settings
# These values represent invalid telemetry sensor signals and will be filtered out.
ODOMETER_SENTINEL_VALUES = {
    -1.0,         # Invalid/missing error code
    0.0,          # Transient GPS/device reset sensor error (real values start at 189.4)
    9999999.0     # Placeholder for sensor fault
}

# Supported date parsing formats for telemetry pings
TIMESTAMP_FORMATS = [
    "%Y-%m-%dT%H:%M:%S",   # e.g., 2026-05-20T15:23:00
    "%Y-%m-%d %H:%M:%S",   # e.g., 2026-05-05 12:23:00
    "%d/%m/%Y %H:%M",      # e.g., 15/05/2026 14:00
    "%d-%b-%Y %H:%M:%S",   # e.g., 15-May-2026 09:38:00
]

# The active status window configuration (days)
ACTIVE_DAYS_THRESHOLD_DAYS = 7
