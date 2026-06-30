from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.encoders import jsonable_encoder

from app.core.exceptions import VehicleNotFoundError, DataProcessingError
from app.core.logging import logger
from app.services.data_processor import DataProcessor
from app.api.routes import router as api_router
from app.api.schemas import ErrorResponse, ErrorDetail


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown procedures."""
    logger.info("Initializing Carnot Telematics API server...")
    
    try:
        processor = DataProcessor()
        processor.load_and_process_telematics()
        app.state.processor = processor
        logger.info("Carnot Telematics API cache precomputed successfully.")
    except Exception as e:
        logger.critical(f"Critical initialization failure during CSV data loading: {str(e)}")
        app.state.processor = None
        
    yield
    
    logger.info("Shutting down Carnot Telematics API server...")


app = FastAPI(
    title="Carnot Telematics API",
    description=(
        "Backend REST API to serve processed telematics device odometer data "
        "and usage metrics for tractors."
    ),
    version="1.0.0",
    lifespan=lifespan
)


# Exception Handlers
@app.exception_handler(VehicleNotFoundError)
async def vehicle_not_found_exception_handler(request: Request, exc: VehicleNotFoundError):
    logger.warning(f"Request failed: vehicle '{exc.device_id}' not registered in vehicles.csv")
    error_detail = ErrorDetail(
        error_code="VEHICLE_NOT_FOUND",
        message=str(exc),
        device_id=exc.device_id
    )
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content=jsonable_encoder(ErrorResponse(detail=error_detail))
    )


@app.exception_handler(DataProcessingError)
async def data_processing_exception_handler(request: Request, exc: DataProcessingError):
    logger.error(f"Internal file/data processing exception: {str(exc)}")
    error_detail = ErrorDetail(
        error_code="DATA_PROCESSING_ERROR",
        message="An error occurred while loading or parsing the telemetry CSV datasets.",
        device_id=None
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=jsonable_encoder(ErrorResponse(detail=error_detail))
    )


# Health check route
@app.get("/health", status_code=status.HTTP_200_OK, tags=["System"])
async def health_check():
    """Simple status check to verify API service availability."""
    return {"status": "healthy", "service": "carnot-telematics-api"}


# Include routes
app.include_router(api_router, tags=["Usage"])


# Frontend dashboard serving from root '/'
@app.get("/", response_class=HTMLResponse, tags=["Dashboard"])
async def get_dashboard():
    """Serves the main interactive telematics client dashboard."""
    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Carnot Telematics Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-primary: #0a0f1d;
            --bg-secondary: rgba(20, 27, 47, 0.7);
            --bg-card: rgba(30, 41, 71, 0.4);
            --border-color: rgba(255, 255, 255, 0.08);
            --text-primary: #f3f4f6;
            --text-secondary: #9ca3af;
            
            --color-active: #10b981;
            --color-inactive: #f59e0b;
            --color-nodata: #ef4444;
            --color-accent: #3b82f6;
            
            --glow-active: rgba(16, 185, 129, 0.15);
            --glow-inactive: rgba(245, 158, 11, 0.15);
            --glow-nodata: rgba(239, 68, 68, 0.15);
            --glow-accent: rgba(59, 130, 246, 0.15);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Outfit', sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
            height: 100vh;
            display: flex;
            overflow: hidden;
            background-image: 
                radial-gradient(circle at 10% 20%, rgba(59, 130, 246, 0.08) 0%, transparent 40%),
                radial-gradient(circle at 90% 80%, rgba(16, 185, 129, 0.05) 0%, transparent 45%);
        }

        /* Sidebar Container */
        .sidebar {
            width: 380px;
            background-color: var(--bg-secondary);
            border-right: 1px solid var(--border-color);
            display: flex;
            flex-direction: column;
            height: 100%;
            backdrop-filter: blur(20px);
            z-index: 10;
        }

        .sidebar-header {
            padding: 24px;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            flex-direction: column;
            gap: 12px;
        }

        .brand {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .logo-box {
            width: 32px;
            height: 32px;
            background: linear-gradient(135deg, var(--color-accent), var(--color-active));
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 18px;
            color: white;
            box-shadow: 0 0 15px var(--glow-accent);
        }

        .brand-name {
            font-size: 20px;
            font-weight: 700;
            letter-spacing: 0.5px;
            background: linear-gradient(to right, #ffffff, #9ca3af);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .search-container {
            position: relative;
        }

        .search-input {
            width: 100%;
            background-color: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 12px 16px;
            color: var(--text-primary);
            font-family: inherit;
            font-size: 14px;
            outline: none;
            transition: all 0.3s ease;
        }

        .search-input:focus {
            border-color: var(--color-accent);
            box-shadow: 0 0 10px var(--glow-accent);
        }

        /* Fleet Metrics mini dashboard */
        .fleet-summary {
            padding: 16px 24px;
            background: rgba(255, 255, 255, 0.02);
            border-bottom: 1px solid var(--border-color);
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
        }

        .summary-card {
            background-color: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 10px;
            text-align: center;
        }

        .summary-label {
            font-size: 10px;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .summary-value {
            font-size: 16px;
            font-weight: 600;
        }

        .summary-value.active { color: var(--color-active); }
        .summary-value.inactive { color: var(--color-inactive); }
        .summary-value.nodata { color: var(--color-nodata); }

        /* Sidebar Scrolling Vehicle List */
        .vehicle-list {
            flex: 1;
            overflow-y: auto;
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }

        .vehicle-list::-webkit-scrollbar {
            width: 6px;
        }

        .vehicle-list::-webkit-scrollbar-thumb {
            background-color: rgba(255, 255, 255, 0.1);
            border-radius: 3px;
        }

        .vehicle-item {
            background-color: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 16px;
            cursor: pointer;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .vehicle-item:hover {
            transform: translateY(-2px);
            border-color: rgba(255, 255, 255, 0.2);
            background-color: rgba(255, 255, 255, 0.05);
        }

        .vehicle-item.selected {
            background-color: rgba(59, 130, 246, 0.1);
            border-color: var(--color-accent);
            box-shadow: 0 0 15px rgba(59, 130, 246, 0.1);
        }

        .vehicle-info {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .vehicle-id-row {
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .vehicle-id {
            font-weight: 600;
            font-size: 15px;
        }

        .vehicle-model {
            font-size: 12px;
            color: var(--text-secondary);
        }

        .vehicle-distance {
            font-size: 13px;
            font-weight: 500;
            color: var(--text-secondary);
        }

        .vehicle-distance span {
            color: var(--text-primary);
            font-weight: 600;
        }

        /* Status Badge Pill */
        .status-badge {
            font-size: 10px;
            font-weight: 600;
            text-transform: uppercase;
            padding: 4px 8px;
            border-radius: 20px;
            letter-spacing: 0.5px;
        }

        .status-badge.active {
            background-color: rgba(16, 185, 129, 0.1);
            color: var(--color-active);
            border: 1px solid rgba(16, 185, 129, 0.2);
        }

        .status-badge.inactive {
            background-color: rgba(245, 158, 11, 0.1);
            color: var(--color-inactive);
            border: 1px solid rgba(245, 158, 11, 0.2);
        }

        .status-badge.no_data {
            background-color: rgba(239, 68, 68, 0.1);
            color: var(--color-nodata);
            border: 1px solid rgba(239, 68, 68, 0.2);
        }

        /* Main Details Content Pane */
        .main-pane {
            flex: 1;
            padding: 40px;
            display: flex;
            flex-direction: column;
            gap: 30px;
            overflow-y: auto;
            justify-content: center;
        }

        .welcome-pane {
            text-align: center;
            max-width: 500px;
            margin: 0 auto;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 20px;
        }

        .welcome-icon {
            width: 80px;
            height: 80px;
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid var(--border-color);
            border-radius: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 32px;
            color: var(--color-accent);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
        }

        .welcome-pane h2 {
            font-size: 28px;
            font-weight: 700;
            margin-bottom: 8px;
        }

        .welcome-pane p {
            color: var(--text-secondary);
            font-size: 15px;
            line-height: 1.6;
        }

        /* Active Detail Dashboard Layout */
        .detail-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding-bottom: 20px;
            border-bottom: 1px solid var(--border-color);
        }

        .detail-title-block {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .detail-device-id {
            font-size: 32px;
            font-weight: 700;
            letter-spacing: -0.5px;
        }

        .detail-reg-no {
            font-size: 16px;
            color: var(--text-secondary);
            font-weight: 400;
        }

        /* Metrics grid */
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 24px;
        }

        .metric-card {
            background-color: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 30px;
            display: flex;
            align-items: center;
            gap: 24px;
            position: relative;
            overflow: hidden;
            backdrop-filter: blur(10px);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
        }

        .metric-card::before {
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 4px;
            height: 100%;
        }

        .metric-card.distance::before { background-color: var(--color-accent); }
        .metric-card.active-days::before { background-color: var(--color-active); }

        .metric-icon-wrapper {
            width: 60px;
            height: 60px;
            border-radius: 14px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 24px;
        }

        .metric-card.distance .metric-icon-wrapper {
            background-color: rgba(59, 130, 246, 0.1);
            color: var(--color-accent);
            border: 1px solid rgba(59, 130, 246, 0.2);
        }

        .metric-card.active-days .metric-icon-wrapper {
            background-color: rgba(16, 185, 129, 0.1);
            color: var(--color-active);
            border: 1px solid rgba(16, 185, 129, 0.2);
        }

        .metric-text {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .metric-card-label {
            font-size: 13px;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        .metric-card-value {
            font-size: 36px;
            font-weight: 700;
            line-height: 1;
        }

        .metric-card-value span {
            font-size: 16px;
            font-weight: 400;
            color: var(--text-secondary);
            margin-left: 4px;
        }

        /* Vehicle Metadata Cards */
        .meta-section-title {
            font-size: 14px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-secondary);
            font-weight: 600;
            margin-bottom: 12px;
        }

        .meta-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
        }

        .meta-item {
            background-color: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .meta-label {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-secondary);
        }

        .meta-value {
            font-size: 16px;
            font-weight: 600;
            color: var(--text-primary);
        }

        /* Telematics status summary box */
        .telematics-summary-box {
            background-color: rgba(255, 255, 255, 0.02);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 24px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 20px;
        }

        .summary-status-info {
            display: flex;
            flex-direction: column;
            gap: 6px;
            flex: 1;
        }

        .status-title {
            font-size: 18px;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .status-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
        }

        .status-dot.active { background-color: var(--color-active); box-shadow: 0 0 10px var(--color-active); }
        .status-dot.inactive { background-color: var(--color-inactive); box-shadow: 0 0 10px var(--color-inactive); }
        .status-dot.no_data { background-color: var(--color-nodata); box-shadow: 0 0 10px var(--color-nodata); }

        .status-desc {
            font-size: 13px;
            color: var(--text-secondary);
            line-height: 1.5;
        }

        /* Hidden Utility classes */
        .hidden {
            display: none !important;
        }

        /* Loading animation style */
        .spinner {
            border: 3px solid rgba(255, 255, 255, 0.1);
            width: 40px;
            height: 40px;
            border-radius: 50%;
            border-left-color: var(--color-accent);
            animation: spin 1s linear infinite;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
    </style>
</head>
<body>

    <!-- Sidebar Listing -->
    <div class="sidebar">
        <div class="sidebar-header">
            <div class="brand">
                <div class="logo-box">C</div>
                <span class="brand-name">CARNOT Telematics</span>
            </div>
            <div class="search-container">
                <input type="text" id="searchInput" class="search-input" placeholder="Search device_id or model..." oninput="filterVehicles()">
            </div>
        </div>
        
        <!-- Fleet metrics dashboard -->
        <div class="fleet-summary">
            <div class="summary-card">
                <div class="summary-label">Active</div>
                <div id="fleetActive" class="summary-value active">0</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Inactive</div>
                <div id="fleetInactive" class="summary-value inactive">0</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">No Data</div>
                <div id="fleetNoData" class="summary-value nodata">0</div>
            </div>
        </div>

        <div id="vehicleList" class="vehicle-list">
            <!-- Spinner during loading -->
            <div style="display: flex; justify-content: center; padding: 40px;">
                <div class="spinner"></div>
            </div>
        </div>
    </div>

    <!-- Main Details Display Pane -->
    <div class="main-pane">
        <!-- Welcome state when no vehicle is selected -->
        <div id="welcomeView" class="welcome-pane">
            <div class="welcome-icon">🚜</div>
            <h2>Carnot Fleet Telematics</h2>
            <p>Select a tractor vehicle from the left sidebar to load its real-time telemetry metrics, odometer distance calculations, and active threshold status details.</p>
        </div>

        <!-- Detail display layout -->
        <div id="detailView" class="hidden" style="display: flex; flex-direction: column; gap: 30px;">
            <div class="detail-header">
                <div class="detail-title-block">
                    <h1 id="detailDeviceId" class="detail-device-id">D2001</h1>
                    <span id="detailRegNo" class="detail-reg-no">MH096305</span>
                </div>
                <div id="detailStatusBadge" class="status-badge">active</div>
            </div>

            <!-- Primary usage calculations -->
            <div class="metrics-grid">
                <div class="metric-card distance">
                    <div class="metric-icon-wrapper">📍</div>
                    <div class="metric-text">
                        <span class="metric-card-label">Total Distance</span>
                        <div class="metric-card-value" id="detailDistance">0.00<span>km</span></div>
                    </div>
                </div>
                <div class="metric-card active-days">
                    <div class="metric-icon-wrapper">📅</div>
                    <div class="metric-text">
                        <span class="metric-card-label">Active Days</span>
                        <div class="metric-card-value" id="detailActiveDays">0<span>days</span></div>
                    </div>
                </div>
            </div>

            <!-- Vehicle registration metadata details -->
            <div>
                <h3 class="meta-section-title">Vehicle Metadata Details</h3>
                <div class="meta-grid">
                    <div class="meta-item">
                        <span class="meta-label">Model Name</span>
                        <span class="meta-value" id="detailModel">CarnotX 45</span>
                    </div>
                    <div class="meta-item">
                        <span class="meta-label">Registered Region</span>
                        <span class="meta-value" id="detailRegion">Sangli</span>
                    </div>
                    <div class="meta-item">
                        <span class="meta-label">Owner Classification</span>
                        <span class="meta-value" id="detailOwnerType">dealer</span>
                    </div>
                    <div class="meta-item">
                        <span class="meta-label">Hardware Device ID</span>
                        <span class="meta-value" id="detailHardwareId">D2001</span>
                    </div>
                </div>
            </div>

            <!-- Telematics interpretation analysis -->
            <div class="telematics-summary-box">
                <div class="summary-status-info">
                    <div class="status-title">
                        <div id="statusIndicatorDot" class="status-dot"></div>
                        <span id="statusIndicatorText">Vehicle is Active</span>
                    </div>
                    <p class="status-desc" id="statusIndicatorDescription">
                        This vehicle recorded valid telemetry movement within the last 7 days of the dataset period. Odometer sensors are fully functional.
                    </p>
                </div>
            </div>
        </div>
    </div>

    <script>
        let allVehicles = [];
        let selectedId = null;

        // Initialize dashboard and load all vehicles
        window.addEventListener('DOMContentLoaded', async () => {
            await fetchFleetUsage();
        });

        // Fetch fleet statistics and populate sidebar
        async function fetchFleetUsage() {
            try {
                const response = await fetch('/vehicles');
                if (!response.ok) throw new Error("Failed to fetch fleet data");
                
                allVehicles = await response.json();
                
                // Sort vehicles alphabetically by device_id
                allVehicles.sort((a, b) => a.device_id.localeCompare(b.device_id));
                
                calculateFleetSummaries();
                renderVehicleList(allVehicles);
            } catch (error) {
                console.error("Error loading fleet telematics:", error);
                document.getElementById('vehicleList').innerHTML = `
                    <div style="color: var(--color-nodata); text-align: center; padding: 20px; font-size: 14px;">
                        Failed to load vehicle telemetry datasets. Ensure API is running.
                    </div>
                `;
            }
        }

        // Calculate metadata counts for the fleet dashboard
        function calculateFleetSummaries() {
            let activeCount = 0;
            let inactiveCount = 0;
            let noDataCount = 0;

            allVehicles.forEach(v => {
                if (v.status === 'active') activeCount++;
                else if (v.status === 'inactive') inactiveCount++;
                else if (v.status === 'no_data') noDataCount++;
            });

            document.getElementById('fleetActive').innerText = activeCount;
            document.getElementById('fleetInactive').innerText = inactiveCount;
            document.getElementById('fleetNoData').innerText = noDataCount;
        }

        // Render the filtered sidebar elements
        function renderVehicleList(list) {
            const listContainer = document.getElementById('vehicleList');
            if (list.length === 0) {
                listContainer.innerHTML = `
                    <div style="color: var(--text-secondary); text-align: center; padding: 40px; font-size: 14px;">
                        No matching vehicles found.
                    </div>
                `;
                return;
            }

            listContainer.innerHTML = list.map(v => `
                <div class="vehicle-item ${selectedId === v.device_id ? 'selected' : ''}" onclick="selectVehicle('${v.device_id}')" data-id="${v.device_id}">
                    <div class="vehicle-info">
                        <div class="vehicle-id-row">
                            <span class="vehicle-id">${v.device_id}</span>
                            <span class="status-badge ${v.status}">${v.status.replace('_', ' ')}</span>
                        </div>
                        <span class="vehicle-model">${v.model} | ${v.region}</span>
                        <span class="vehicle-distance">Travel: <span>${v.total_distance_km.toFixed(1)} km</span></span>
                    </div>
                </div>
            `).join('');
        }

        // Filter sidebar search inputs
        function filterVehicles() {
            const query = document.getElementById('searchInput').value.toLowerCase();
            const filtered = allVehicles.filter(v => 
                v.device_id.toLowerCase().includes(query) || 
                v.model.toLowerCase().includes(query) ||
                v.region.toLowerCase().includes(query)
            );
            renderVehicleList(filtered);
        }

        // Fetch usage calculations and populate right details pane
        function selectVehicle(deviceId) {
            selectedId = deviceId;
            
            // Highlight the selected item in the list
            document.querySelectorAll('.vehicle-item').forEach(item => {
                item.classList.remove('selected');
                if (item.getAttribute('data-id') === deviceId) {
                    item.classList.add('selected');
                }
            });

            const vehicle = allVehicles.find(v => v.device_id === deviceId);
            if (!vehicle) return;

            // Hide welcome screen and show details screen
            document.getElementById('welcomeView').classList.add('hidden');
            const detailPane = document.getElementById('detailView');
            detailPane.classList.remove('hidden');

            // Populate core fields
            document.getElementById('detailDeviceId').innerText = vehicle.device_id;
            document.getElementById('detailRegNo').innerText = vehicle.registration_no;
            document.getElementById('detailDistance').innerHTML = `${vehicle.total_distance_km.toFixed(1)}<span>km</span>`;
            document.getElementById('detailActiveDays').innerHTML = `${vehicle.active_days}<span>days</span>`;
            
            // Populate meta details
            document.getElementById('detailModel').innerText = vehicle.model;
            document.getElementById('detailRegion').innerText = vehicle.region;
            document.getElementById('detailOwnerType').innerText = vehicle.owner_type.charAt(0).toUpperCase() + vehicle.owner_type.slice(1);
            document.getElementById('detailHardwareId').innerText = vehicle.device_id;

            // Status Badge configuration
            const badge = document.getElementById('detailStatusBadge');
            badge.className = `status-badge ${vehicle.status}`;
            badge.innerText = vehicle.status.replace('_', ' ');

            // Telematics bottom helper box updates
            const dot = document.getElementById('statusIndicatorDot');
            dot.className = `status-dot ${vehicle.status}`;
            
            const title = document.getElementById('statusIndicatorText');
            const desc = document.getElementById('statusIndicatorDescription');

            if (vehicle.status === 'active') {
                title.innerText = "Vehicle is Active";
                desc.innerText = `This vehicle recorded valid telemetry movement within the last 7 days of the dataset period (${vehicle.active_days} total active days). Odometer sensors are fully functional.`;
            } else if (vehicle.status === 'inactive') {
                title.innerText = "Vehicle is Inactive";
                desc.innerText = `This vehicle has historical telemetry pings and traveled ${vehicle.total_distance_km.toFixed(1)} km, but recorded no movement during the last 7 days of the dataset period.`;
            } else {
                title.innerText = "No Telematics Data Available";
                desc.innerText = "This vehicle exists in the master registry but has sent zero telemetry pings. Odometer and GPS tracking are currently uninitialized.";
            }
        }
    </script>
</body>
</html>
"""
    return HTMLResponse(content=html_content, status_code=200)
