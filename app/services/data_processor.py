import csv
from datetime import datetime, date, timedelta
import collections
from typing import Dict, Any, Set, List, Optional

from app.core.config import (
    VEHICLES_CSV_PATH,
    PINGS_CSV_PATH,
    ODOMETER_SENTINEL_VALUES,
    TIMESTAMP_FORMATS,
    ACTIVE_DAYS_THRESHOLD_DAYS,
)
from app.core.logging import logger
from app.core.exceptions import DataProcessingError


class DataProcessor:
    def __init__(self):
        # Maps device_id -> vehicle metadata dict
        self.vehicles: Dict[str, Dict[str, str]] = {}
        # Maps device_id -> computed usage dict
        self.usage_cache: Dict[str, Dict[str, Any]] = {}
        # Metadata on loading
        self.global_max_ts: Optional[datetime] = None

    def try_parse_date(self, ts_str: str) -> Optional[datetime]:
        """Tries to parse a timestamp string against configured formats."""
        cleaned_ts = ts_str.strip()
        for fmt in TIMESTAMP_FORMATS:
            try:
                return datetime.strptime(cleaned_ts, fmt)
            except ValueError:
                pass
        return None

    def load_vehicles(self) -> None:
        """Loads and deduplicates vehicle metadata from vehicles.csv."""
        logger.info(f"Loading vehicle master from {VEHICLES_CSV_PATH}")
        try:
            with open(VEHICLES_CSV_PATH, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                row_count = 0
                dup_count = 0
                for row in reader:
                    row_count += 1
                    dev_id = row.get("device_id")
                    if not dev_id:
                        continue
                    
                    if dev_id in self.vehicles:
                        dup_count += 1
                        logger.warning(
                            f"Duplicate vehicle detected: {dev_id}. "
                            f"Existing: {self.vehicles[dev_id]} | Ignored new row: {row}"
                        )
                        continue
                    
                    self.vehicles[dev_id] = {
                        "device_id": dev_id,
                        "registration_no": row.get("registration_no", ""),
                        "model": row.get("model", ""),
                        "region": row.get("region", ""),
                        "owner_type": row.get("owner_type", ""),
                    }
                logger.info(f"Loaded {len(self.vehicles)} unique vehicles. Ignored {dup_count} duplicates.")
        except Exception as e:
            logger.error(f"Failed to load vehicles CSV: {str(e)}")
            raise DataProcessingError(f"Error reading vehicles.csv: {str(e)}") from e

    def load_and_process_telematics(self) -> None:
        """Loads pings.csv, cleans telemetry anomalies, and computes usage statistics."""
        logger.info(f"Loading and processing telematics data from {PINGS_CSV_PATH}")
        
        # Load vehicles if not already loaded
        if not self.vehicles:
            self.load_vehicles()

        pings_by_vehicle = collections.defaultdict(list)
        unregistered_vehicles: Set[str] = set()
        
        # Counters for logging statistics
        invalid_ts_count = 0
        missing_odom_count = 0
        sentinel_odom_count = 0
        total_pings_read = 0

        try:
            with open(PINGS_CSV_PATH, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    total_pings_read += 1
                    dev_id = row.get("device_id")
                    ts_str = row.get("ts")
                    odom_str = row.get("odometer_km")

                    if not dev_id:
                        continue

                    # Track if device is unregistered
                    if dev_id not in self.vehicles:
                        unregistered_vehicles.add(dev_id)

                    # 1. Parse date
                    dt = None
                    if ts_str:
                        dt = self.try_parse_date(ts_str)
                    if not dt:
                        invalid_ts_count += 1
                        # Log high-frequency telemetry parse warnings only as debug/info to avoid flooding logs
                        continue

                    # 2. Parse odometer & clean outlier readings
                    odom = None
                    if odom_str and odom_str.strip() != "":
                        try:
                            val = float(odom_str)
                            # Filter out placeholders: <= 0 or the sentinel (9999999.0)
                            if val in ODOMETER_SENTINEL_VALUES or val <= 0.0:
                                sentinel_odom_count += 1
                            else:
                                odom = val
                        except ValueError:
                            missing_odom_count += 1
                    else:
                        missing_odom_count += 1

                    pings_by_vehicle[dev_id].append({
                        "ts": dt,
                        "odom": odom
                    })
        except Exception as e:
            logger.error(f"Failed to load telematics CSV: {str(e)}")
            raise DataProcessingError(f"Error reading pings.csv: {str(e)}") from e

        # Report unregistered vehicle pings
        if unregistered_vehicles:
            logger.info(f"Detected pings for {len(unregistered_vehicles)} unregistered device_ids: {unregistered_vehicles}")

        logger.info(
            f"Parsed {total_pings_read} raw pings. "
            f"Discarded {invalid_ts_count} invalid timestamps, "
            f"{missing_odom_count} empty/invalid odometers, and "
            f"{sentinel_odom_count} outlier/sentinel odometer readings."
        )

        # 3. Find global data period boundaries
        all_timestamps = [p["ts"] for pings in pings_by_vehicle.values() for p in pings]
        if not all_timestamps:
            logger.warning("No valid timestamps found in telematics data.")
            self.global_max_ts = datetime.utcnow()
        else:
            self.global_max_ts = max(all_timestamps)
            min_ts = min(all_timestamps)
            logger.info(f"Dataset Telematics Period: {min_ts} to {self.global_max_ts}")

        active_period_start = self.global_max_ts - timedelta(days=ACTIVE_DAYS_THRESHOLD_DAYS)
        logger.info(f"Status Active Threshold Start: {active_period_start}")

        # 4. Compute statistics per registered vehicle
        for dev_id, vehicle_meta in self.vehicles.items():
            pings = pings_by_vehicle.get(dev_id, [])
            
            # Case 1: No telemetry pings at all
            if not pings:
                self.usage_cache[dev_id] = {
                    **vehicle_meta,
                    "total_distance_km": 0.0,
                    "active_days": 0,
                    "status": "no_data"
                }
                continue

            # Sort by timestamp in chronological order
            pings.sort(key=lambda x: x["ts"])

            # Filter to points with valid odometer readings
            valid_odom_pings = [p for p in pings if p["odom"] is not None]

            total_distance = 0.0
            active_days_set: Set[date] = set()
            moved_in_last_7_days = False

            # Trace consecutive valid readings
            for i in range(len(valid_odom_pings)):
                curr_ping = valid_odom_pings[i]
                curr_date = curr_ping["ts"].date()

                if i > 0:
                    prev_ping = valid_odom_pings[i-1]
                    diff = curr_ping["odom"] - prev_ping["odom"]
                    if diff > 0.0:
                        total_distance += diff
                        active_days_set.add(curr_date)
                        if curr_ping["ts"] >= active_period_start:
                            moved_in_last_7_days = True
                    elif diff < 0.0:
                        # Log resets for debugging/informational purposes
                        logger.info(
                            f"Device {dev_id}: Odometer reset detected at {curr_ping['ts']}. "
                            f"{prev_ping['odom']} -> {curr_ping['odom']}."
                        )

            status = "inactive"
            if moved_in_last_7_days:
                status = "active"

            self.usage_cache[dev_id] = {
                **vehicle_meta,
                "total_distance_km": round(total_distance, 2),
                "active_days": len(active_days_set),
                "status": status
            }

        logger.info("Telemetry data processing and caching complete.")

    def get_vehicle_usage(self, device_id: str) -> Dict[str, Any]:
        """Retrieves precomputed telemetry stats for a vehicle.
        
        Raises VehicleNotFoundError if device_id is not in vehicle master.
        """
        # Load and process on demand if not already loaded
        if not self.usage_cache:
            self.load_and_process_telematics()

        # Handle unregistered vehicle query
        from app.core.exceptions import VehicleNotFoundError
        if device_id not in self.vehicles:
            raise VehicleNotFoundError(device_id)

        return self.usage_cache[device_id]
