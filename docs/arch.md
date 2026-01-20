# Wave Data Acquisition System - Architecture

## Overview

The Wave Data Acquisition System is a production-ready Python framework for fetching, validating, and storing metocean wave data from multiple providers (Copernicus Marine Service, ERA5) for offshore assets like FPSOs and risers.

## Design Principles

1. **Provider Abstraction**: Abstract interface for different wave data sources
2. **Type Safety**: Pydantic models for all data structures with validation
3. **Provenance Tracking**: Complete metadata and manifests for all datasets
4. **Partitioned Storage**: S3-compatible directory structure with manifests
5. **Quality Control**: Automated validation of retrieved data
6. **Development/Production Parity**: LocalStack support for local S3 development

## System Architecture

![System Architecture](diagrams/system-architecture.svg)

The system consists of five main layers:

### 1. CLI Layer (`cli.py`)
- **Purpose**: User-facing command-line interface
- **Commands**:
  - `fetch`: Retrieve wave data for asset/riser
  - `location register/list`: Manage FPSO/riser locations
  - `datasets list`: Query stored datasets
  - `config`: Display configuration status
- **Technology**: Click framework

### 2. Orchestration Layer (`retriever.py`)
- **Purpose**: Coordinates the complete fetch workflow
- **Responsibilities**:
  - Load location from registry
  - Select appropriate provider via factory
  - Execute data extraction
  - Perform quality control validation
  - Generate dataset manifest
  - Save data with checksums
- **Key Class**: `WaveDataRetriever`

### 3. Provider Layer (`providers/`)
- **Purpose**: Abstract different wave data sources
- **Pattern**: Strategy pattern with factory
- **Components**:
  - `base.py`: `WaveDataProvider` abstract base class
  - `copernicus.py`: Copernicus Marine Service implementation
  - `era5.py`: ERA5/CDS implementation (stub)
  - `factory.py`: Provider selection based on region policy

### 4. Data Layer (`models.py`)
- **Purpose**: Type-safe data structures
- **Technology**: Pydantic BaseModel
- **Key Models**:
  - `WaveDataRequest`: Fetch request parameters
  - `AssetLocation`: FPSO/riser location with versioning
  - `DatasetManifest`: Complete dataset metadata
  - `LocationManifest`: Location registry metadata
  - `WaveVariables`, `SpatialCoverage`, `TemporalCoverage`, `QualityControl`

### 5. Storage Layer (`storage.py`, `location.py`)
- **Purpose**: Persistent storage management
- **Components**:
  - `S3StorageManager`: S3/LocalStack upload/download
  - `LocationManager`: Asset location registry
- **Storage Structure**: Partitioned directories with manifests

## Data Flow

![Data Flow](diagrams/data-flow.svg)

### Fetch Workflow Sequence

![Fetch Sequence](diagrams/fetch-sequence.svg)

1. **User invokes CLI**: `wave-data fetch --asset-id FPSO-BR-MERO-001 --riser-id RISER-PROD-01 --region brazil --start-date 2022-01-01 --end-date 2022-03-31`

2. **CLI parses arguments** and builds `WaveDataRequest`

3. **Retriever loads location** from registry using `LocationManager`

4. **Factory selects provider** based on region policy (BRAZIL_DEFAULT → Copernicus Global)

5. **Provider extracts data**:
   - Builds `copernicusmarine subset` command
   - Downloads spatial box around location to temp file
   - Loads data with xarray
   - Extracts nearest point or bilinear interpolation
   - Saves to output file
   - Returns extraction metadata

6. **Retriever performs QC**:
   - Check for missing values
   - Detect time gaps
   - Validate value ranges
   - Flag suspicious values

7. **Retriever generates manifest**:
   - Dataset metadata (provider, product, dates)
   - Temporal coverage (records, completeness)
   - Spatial coverage (location, extraction method)
   - Variables (wave parameters)
   - Quality control results
   - File checksums (SHA-256)
   - Attribution

8. **Retriever saves dataset**:
   - Write NetCDF file to partitioned directory
   - Write manifest JSON
   - Write checksums file

9. **Optional S3 upload**: If `--upload-to-s3` flag is set

10. **CLI displays summary**: Records count, quality metrics, file paths

## Core Models

![Class Diagram](diagrams/class-diagram.svg)

### WaveDataRequest
Request parameters for wave data fetch:
- `asset_id`, `riser_id`: Asset identification
- `installation_date`: When asset was installed
- `location_ref`: Location version (default: "latest")
- `region_policy`: Region-specific provider selection
- `provider_override`: Manual provider selection
- `time_end_override`: End date override
- `extraction_method`: nearest | bilinear
- `include_partitions`: Whether to use partitioned storage

### AssetLocation
Asset/riser location with versioning:
- `asset_id`, `riser_id`: Identifiers
- `location_type`: STATIC_POINT | DYNAMIC | TRAJECTORY
- `lat`, `lon`: Coordinates
- `location_valid_from`, `location_valid_to`: Temporal validity
- `uncertainty_radius_m`: Position uncertainty
- `source`: Data source reference
- `location_version`: Version identifier (e.g., "v20251229-001")
- `approval_by`, `approval_date`: Governance

### DatasetManifest
Complete dataset metadata for provenance:
- `dataset_id`: Unique identifier
- `temporal_coverage`: Start/end times, resolution, completeness
- `spatial_coverage`: Location, extraction method, grid resolution
- `variables`: Wave parameter mappings
- `request_parameters`: Original request
- `files`: List with paths, sizes, checksums
- `quality_control`: QC results
- `attribution`: Provider, license, citation
- `retrieval_tool_version`, `retrieval_timestamp`: Tool metadata
- `location_version_used`: Location registry version

### WaveVariables
Wave parameter variable name mappings:
- `hs`: Significant wave height
- `direction`: Wave direction
- `period`: Wave period
- `period_type`: mean | peak
- `wind_sea_hs`, `swell_hs`: Partitioned wave heights
- `wind_sea_direction`, `swell_direction`: Partitioned directions

## Storage Architecture

![Storage Structure](diagrams/storage-structure.svg)

### Directory Partitioning

```
data/raw/
├── source=metocean/
│   ├── provider=copernicus_global/
│   │   ├── asset_id=FPSO-BR-MERO-001/
│   │   │   ├── riser_id=RISER-PROD-01/
│   │   │   │   ├── coverage_start=2022-01-01/
│   │   │   │   │   ├── coverage_end=2022-03-31/
│   │   │   │   │   │   ├── original/
│   │   │   │   │   │   │   └── wave_data.nc           # NetCDF4 file
│   │   │   │   │   │   ├── manifest/
│   │   │   │   │   │   │   └── dataset_manifest.json  # Metadata
│   │   │   │   │   │   └── checksums/
│   │   │   │   │   │       └── sha256sums.txt          # File hashes
```

**Partition Keys**:
1. `source`: Data type (metocean)
2. `provider`: Data source (copernicus_global, era5, etc.)
3. `asset_id`: Asset identifier
4. `riser_id`: Riser identifier
5. `coverage_start`: Dataset start date
6. `coverage_end`: Dataset end date

**Benefits**:
- Efficient queries by asset/date
- S3-compatible structure
- Easy to manage and clean up
- Compatible with data lakes (Athena, Spark)

### Location Registry

```
data/locations/
├── asset_id=FPSO-BR-MERO-001/
│   ├── riser_id=RISER-PROD-01/
│   │   ├── version=v20251229-001/
│   │   │   ├── location.parquet              # Location data
│   │   │   └── location_manifest.json        # Manifest with checksums
│   │   └── version=v20251229-002/
│   │       └── ...
```

**Versioning**: Each location update creates a new version with timestamp-based identifier.

## Provider System

### Abstract Base Class

```python
class WaveDataProvider(ABC):
    """Abstract base class for wave data providers."""
    
    @abstractmethod
    def extract_point_data(
        self,
        product_id: str,
        lat: float,
        lon: float,
        start_time: datetime,
        end_time: datetime,
        variables: list[str],
        output_path: Path,
        extraction_method: ExtractionMethod,
    ) -> dict:
        """Extract wave data for a single point location."""
        pass
```

### Copernicus Provider

**Implementation**: Uses `copernicusmarine` CLI tool via subprocess

**Product**: `cmems_mod_glo_wav_my_0.2deg_PT3H-i` (Global Ocean Waves Reanalysis)

**Resolution**: 0.2° (~20km), 3-hourly

**Variables**:
- VHM0: Spectral significant wave height
- VMDR: Mean wave direction
- VTM10: Mean wave period
- VHM0_WW: Wind sea significant wave height
- VHM0_SW1: Primary swell significant wave height

**Authentication**: Copernicus Marine Service credentials (username/password)

**Extraction Method**:
1. Download spatial box (±0.1° around point)
2. Load with xarray
3. Extract nearest grid point or bilinear interpolation
4. Save as 1D time series
5. Clean up temporary file

### ERA5 Provider (Stub)

**Implementation**: Placeholder for CDS API integration

**Product**: ERA5 wave reanalysis

**Resolution**: 0.5° (~50km), 1-hourly

**Status**: Not yet implemented

### Region Policies

**Purpose**: Select appropriate provider based on geographic region and data requirements

**Available Policies**:
- `BRAZIL_DEFAULT`: Copernicus Global product (good global coverage)
- `NORTHSEA_DEFAULT`: NWS shelf reanalysis (higher resolution for North Sea)

**Factory Pattern**:
```python
def get_provider(
    region_policy: RegionPolicy,
    override: Optional[Provider] = None
) -> WaveDataProvider:
    if override:
        return _create_provider(override)
    
    # Policy mapping
    if region_policy == RegionPolicy.BRAZIL_DEFAULT:
        return CopernicusProvider(Provider.COPERNICUS_GLOBAL)
    elif region_policy == RegionPolicy.NORTHSEA_DEFAULT:
        return CopernicusProvider(Provider.COPERNICUS_NWS)
    # ... etc
```

## Quality Control

### Automated Checks

**Missing Data Detection**:
- Count NaN values per variable
- Calculate missing fraction
- Flag if > 5% missing

**Time Gap Detection**:
- Expected interval: 3 hours (Copernicus) or 1 hour (ERA5)
- Identify gaps > 2× expected interval
- Record gap start/end times

**Value Range Validation**:
- Hs: Expect 0-30m (flag if outside)
- Direction: Expect 0-360°
- Period: Expect 1-30s
- Calculate min/max/mean for reporting

**Suspicious Value Detection**:
- Constant values (std dev near zero)
- Extreme outliers (> 5 sigma from mean)
- Physically impossible combinations

### QualityControl Model

```python
class QualityControl(BaseModel):
    missing_fraction: float          # 0.0 to 1.0
    time_gaps: list[dict]            # [{start, end, duration}]
    suspicious_values: dict[str, Any]  # Flagged issues
    range_checks: dict[str, dict]    # {var: {min, max, mean}}
```

## Configuration Management

### Settings Class

```python
class Settings(BaseSettings):
    # Copernicus Marine Service
    copernicus_username: Optional[str] = None
    copernicus_password: Optional[str] = None
    
    # CDS/ERA5
    cds_api_key: Optional[str] = None
    cds_api_url: str = "https://cds.climate.copernicus.eu/api/v2"
    
    # AWS S3
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_region: str = "us-east-1"
    s3_bucket: str = "wave-data-bucket"
    
    # LocalStack (Development)
    use_localstack: bool = False
    localstack_endpoint: str = "http://localhost:4566"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
```

**Environment Variables**: Load from `.env` file

**LocalStack Auto-Detection**: Set `USE_LOCALSTACK=true` for local development

## Development Setup

### LocalStack Integration

**Purpose**: Local AWS S3 emulation for development without cloud costs

**Docker Compose**:
```yaml
services:
  localstack:
    image: localstack/localstack:4.0
    ports:
      - "4566:4566"
    environment:
      - SERVICES=s3
      - DEBUG=1
    volumes:
      - ./localstack-data:/var/lib/localstack
```

**S3StorageManager Auto-Detection**:
```python
def __init__(self, bucket_name: str = settings.s3_bucket):
    if settings.use_localstack:
        self.s3_client = boto3.client(
            "s3",
            endpoint_url=settings.localstack_endpoint,
            aws_access_key_id="test",
            aws_secret_access_key="test",
        )
    else:
        self.s3_client = boto3.client("s3")
```

### Package Management

**Tool**: uv (fast Python package manager)

**Virtual Environment**:
```bash
uv venv
source .venv/bin/activate
```

**Dependencies** (pyproject.toml):
- pydantic 2.12.5: Data validation
- click 8.3.1: CLI framework
- structlog 25.5.0: Structured logging
- xarray 2025.12.0: NetCDF handling
- copernicusmarine 2.2.3: Copernicus API client
- boto3 1.42.17: AWS S3 client
- pandas 2.3.3: Tabular data

## Logging

### Structured Logging with structlog

**Benefits**:
- JSON output for machine parsing
- Context-aware logging
- Component tagging
- Correlation IDs

**Configuration**:
```python
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
)
```

**Usage**:
```python
logger = structlog.get_logger("copernicus_global")
logger.info("Extracting data", lat=lat, lon=lon, product_id=product_id)
```

**Output**:
```json
{
  "event": "Extracting data",
  "lat": -24.58366,
  "lon": -42.25627,
  "product_id": "cmems_mod_glo_wav_my_0.2deg_PT3H-i",
  "timestamp": "2025-12-29T13:42:18.156715Z",
  "logger": "copernicus_global"
}
```

## Error Handling

### Exception Strategy

**Validation Errors**: Pydantic raises ValidationError with detailed messages

**Provider Errors**: 
- Subprocess failures (copernicusmarine CLI)
- Network timeouts
- Authentication failures
- Wrap in RuntimeError with context

**Storage Errors**:
- Permission denied
- Disk full
- S3 access errors
- Propagate with clear messages

**CLI Error Display**:
```python
try:
    manifest = retriever.fetch_wave_data(request)
except Exception as e:
    click.echo(f"✗ Error: {e}", err=True)
    raise click.Abort()
```

## Testing Strategy

### Unit Tests
- Model validation (Pydantic)
- Provider command construction
- Quality control checks
- Storage path generation

### Integration Tests
- Full fetch workflow with LocalStack
- Location registration
- Manifest generation
- Checksum validation

### End-to-End Tests
- Real Copernicus API calls (with credentials)
- Complete FPSO data fetch
- S3 upload/download

## Future Enhancements

### Near-term
1. **ERA5 Provider**: Complete CDS API integration
2. **Parallel Fetching**: Multi-asset batch processing
3. **Data Validation**: Advanced QC rules (spectral checks, inter-variable consistency)
4. **CLI Improvements**: Progress bars, better error messages

### Medium-term
1. **Additional Providers**: NOAA WaveWatch III, ECMWF operational
2. **Forecast Data**: Real-time wave forecasts
3. **Data Processing**: Derived statistics (extremes, return periods)
4. **Web API**: REST API for programmatic access

### Long-term
1. **Machine Learning**: Wave parameter prediction models
2. **Visualization**: Interactive dashboards (Plotly, Streamlit)
3. **Data Catalog**: Searchable metadata store
4. **Multi-location**: Spatial interpolation for track lines

## Performance Considerations

### Data Volume
- 90 days @ 3-hourly = 720 records
- 5 variables × 8 bytes = 40 bytes/record
- ~29 KB per fetch (plus metadata)

### Network
- Copernicus downloads: ~20-50 KB for point extractions
- Typical fetch time: 5-15 seconds
- S3 uploads: < 1 second for small files

### Optimization Opportunities
1. **Caching**: Store downloaded boxes for nearby locations
2. **Batch Requests**: Group multiple time periods
3. **Compression**: GZIP NetCDF files (5-10× reduction)
4. **Parallel Downloads**: Multiple assets simultaneously

## Security

### Credentials Management
- Never commit credentials to git
- Use `.env` file (gitignored)
- Support environment variables
- Rotate credentials regularly

### Data Access
- S3 bucket policies
- IAM roles for EC2/Lambda
- Signed URLs for temporary access
- Audit logs

### API Rate Limiting
- Copernicus: Respect fair use policy
- CDS: 2 requests/second, 100 requests/day (anonymous)
- Implement exponential backoff
- Cache results

## Deployment

### Local Development
```bash
# Setup
git clone <repo>
cd wave-data
uv venv && source .venv/bin/activate
uv pip install -e .

# Configure
cp .env.example .env
# Edit .env with credentials

# LocalStack
docker-compose up -d

# Run
wave-data fetch --asset-id FPSO-BR-MERO-001 --riser-id RISER-PROD-01 \
  --region brazil --start-date 2022-01-01 --end-date 2022-03-31
```

### Production (EC2/ECS)
- Package as Docker container
- Store credentials in AWS Secrets Manager
- Use IAM roles (no explicit credentials)
- S3 bucket with versioning enabled
- CloudWatch logs for monitoring

### Scheduled Fetching (Lambda/Airflow)
- Daily/weekly batch jobs
- Fetch new data as available
- Update existing datasets
- Quality monitoring

## Maintenance

### Monitoring
- Log all fetch operations
- Track success/failure rates
- Alert on QC failures
- Monitor S3 storage usage

### Data Lifecycle
- Retention policies (e.g., keep raw data 7 years)
- Archive old datasets to Glacier
- Clean up temporary files
- Periodic checksum verification

### Provider Updates
- Monitor API changes
- Test with new product versions
- Update variable mappings
- Document breaking changes

## References

### External APIs
- [Copernicus Marine Service](https://marine.copernicus.eu)
- [CDS API Documentation](https://cds.climate.copernicus.eu/api-how-to)
- [ERA5 Wave Parameters](https://confluence.ecmwf.int/display/CKB/ERA5)

### Standards
- [CF Conventions](http://cfconventions.org/) - NetCDF metadata
- [OGC WKT](https://www.ogc.org/standards/wkt-crs) - Coordinate reference systems
- [ISO 8601](https://www.iso.org/iso-8601-date-and-time-format.html) - Date/time format

### Tools
- [xarray](https://xarray.dev/) - NetCDF/scientific data
- [Pydantic](https://docs.pydantic.dev/) - Data validation
- [Click](https://click.palletsprojects.com/) - CLI framework
- [structlog](https://www.structlog.org/) - Structured logging
- [LocalStack](https://localstack.cloud/) - AWS emulation
