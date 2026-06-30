import pytest
from datetime import datetime, timedelta
from app.services.data_processor import DataProcessor
from app.core.exceptions import VehicleNotFoundError


def test_try_parse_date():
    processor = DataProcessor()
    
    # Test valid formats
    assert processor.try_parse_date("2026-05-20T15:23:00") == datetime(2026, 5, 20, 15, 23, 0)
    assert processor.try_parse_date("2026-05-05 12:23:00") == datetime(2026, 5, 5, 12, 23, 0)
    assert processor.try_parse_date("15/05/2026 14:00") == datetime(2026, 5, 15, 14, 0, 0)
    assert processor.try_parse_date("15-May-2026 09:38:00") == datetime(2026, 5, 15, 9, 38, 0)
    
    # Test invalid format
    assert processor.try_parse_date("invalid-date-string") is None
    assert processor.try_parse_date("") is None


def test_calculation_with_resets_and_sentinels(monkeypatch, tmp_path):
    # Create temp CSV files
    vehicles_file = tmp_path / "test_vehicles.csv"
    pings_file = tmp_path / "test_pings.csv"
    
    # Write vehicle metadata (D1001 is standard, D1002 is duplicate in raw CSV)
    vehicles_content = (
        "device_id,registration_no,model,region,owner_type\n"
        "D1001,REG123,Model A,Region X,individual\n"
        "D1001,REG123,Model A,Region Y,individual\n"  # Duplicate D1001 to test deduplication
        "D1002,REG456,Model B,Region Y,fleet\n"
    )
    vehicles_file.write_text(vehicles_content, encoding="utf-8")
    
    # Write pings:
    # We will test:
    # 1. Normal increase (100 -> 110: +10)
    # 2. Sentinel value (9999999.0): should be filtered out
    # 3. Sentinel value (-1.0): should be filtered out
    # 4. Zero sensor glitch (0.0): should be filtered out
    # 5. Odometer drop (110 -> 50): reset. Don't count as travel.
    # 6. Normal increase after reset (50 -> 65: +15). Total = 10 + 15 = 25.
    pings_content = (
        "device_id,ts,ignition,odometer_km\n"
        # Vehicle D1001 (Valid travel & glitches)
        "D1001,2026-05-01T08:00:00,ON,100.0\n"
        "D1001,2026-05-01T09:00:00,ON,110.0\n"            # +10 km
        "D1001,2026-05-01T10:00:00,ON,9999999.0\n"         # Outlier (ignored)
        "D1001,2026-05-01T11:00:00,ON,-1.0\n"              # Outlier (ignored)
        "D1001,2026-05-01T12:00:00,ON,0.0\n"               # Glitch (ignored)
        "D1001,2026-05-01T13:00:00,ON,50.0\n"              # Drop/Reset from 110 to 50 (no travel count)
        "D1001,2026-05-01T14:00:00,ON,65.0\n"              # +15 km
        # Vehicle D1002 (Only invalid/empty pings)
        "D1002,2026-05-01T08:00:00,OFF,\n"
        "D1002,2026-05-01T09:00:00,OFF,0.0\n"
    )
    pings_file.write_text(pings_content, encoding="utf-8")
    
    # Patch config paths to use our temp files
    monkeypatch.setattr("app.services.data_processor.VEHICLES_CSV_PATH", vehicles_file)
    monkeypatch.setattr("app.services.data_processor.PINGS_CSV_PATH", pings_file)
    
    processor = DataProcessor()
    processor.load_and_process_telematics()
    
    # Check D1001 deduplication & calculations
    assert "D1001" in processor.vehicles
    assert processor.vehicles["D1001"]["region"] == "Region X"  # Deduplicated: kept first
    
    usage_d1001 = processor.get_vehicle_usage("D1001")
    assert usage_d1001["total_distance_km"] == 25.0
    assert usage_d1001["active_days"] == 1
    assert usage_d1001["status"] == "active"


    # Check D1002
    usage_d1002 = processor.get_vehicle_usage("D1002")
    assert usage_d1002["total_distance_km"] == 0.0
    assert usage_d1002["active_days"] == 0
    assert usage_d1002["status"] == "inactive"  # Has pings, but didn't move in the last 7 days (or at all)
