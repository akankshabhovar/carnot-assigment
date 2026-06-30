from fastapi import APIRouter, Request, Depends, HTTPException, status
from app.api.schemas import VehicleUsageResponse, ErrorResponse
from app.services.data_processor import DataProcessor

router = APIRouter()


def get_data_processor(request: Request) -> DataProcessor:
    """Dependency to retrieve the preloaded DataProcessor instance from app state."""
    processor = getattr(request.app.state, "processor", None)
    if not processor:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Data processor is not initialized in the application state."
        )
    return processor


@router.get(
    "/vehicles/{device_id}/usage",
    response_model=VehicleUsageResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Vehicle not found in master dataset"},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponse, "description": "Internal server processing error"}
    },
    summary="Get vehicle telemetry usage statistics",
    description="Calculates and returns total distance traveled, count of active days, and current activity status for a vehicle."
)
async def get_vehicle_usage(
    device_id: str,
    processor: DataProcessor = Depends(get_data_processor)
):
    # Retrieve precomputed telemetry statistics. 
    # Handled exception mapping is configured globally at the app level.
    stats = processor.get_vehicle_usage(device_id)
    return stats


@router.get(
    "/vehicles",
    response_model=list[VehicleUsageResponse],
    summary="Get usage statistics for all vehicles",
    description="Returns telemetry usage statistics (distance, active days, status) for all registered vehicles."
)
async def list_vehicles_usage(
    processor: DataProcessor = Depends(get_data_processor)
):
    return list(processor.usage_cache.values())

