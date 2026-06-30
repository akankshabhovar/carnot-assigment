class VehicleNotFoundError(Exception):
    """Exception raised when a requested vehicle device_id is not in the vehicle master."""
    def __init__(self, device_id: str):
        self.device_id = device_id
        super().__init__(f"Vehicle with device_id '{device_id}' is not registered in the master dataset.")


class DataProcessingError(Exception):
    """Exception raised when the telemetry or vehicle master files cannot be parsed or processed."""
    pass
