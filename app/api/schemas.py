from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, Optional


class VehicleUsageResponse(BaseModel):
    device_id: str = Field(..., description="Unique hardware identifier of the device")
    registration_no: str = Field(..., description="Vehicle registration number")
    model: str = Field(..., description="Vehicle model name")
    region: str = Field(..., description="Region where the vehicle is registered")
    owner_type: str = Field(..., description="Type of owner (e.g., individual, fleet, dealer)")
    total_distance_km: float = Field(..., description="Total cumulative distance traveled in kilometers during the period")
    active_days: int = Field(..., description="Number of unique calendar days when the vehicle actually moved")
    status: Literal["active", "inactive", "no_data"] = Field(
        ...,
        description="Current usage status: active (moved in last 7 days), inactive (has pings but no movement in last 7 days), no_data (no telemetry pings)"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "device_id": "D2004",
                "registration_no": "MH098104",
                "model": "Swaraj 744",
                "region": "Kolhapur",
                "owner_type": "individual",
                "total_distance_km": 884.3,
                "active_days": 18,
                "status": "inactive"
            }
        }
    )


class ErrorDetail(BaseModel):
    error_code: str = Field(..., description="A unique code identifying the specific error type")
    message: str = Field(..., description="A human-readable description of the error")
    device_id: Optional[str] = Field(None, description="The device_id associated with the error, if applicable")


class ErrorResponse(BaseModel):
    detail: ErrorDetail

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "detail": {
                    "error_code": "VEHICLE_NOT_FOUND",
                    "message": "Vehicle with device_id 'D9001' is not registered in the master dataset.",
                    "device_id": "D9001"
                }
            }
        }
    )
