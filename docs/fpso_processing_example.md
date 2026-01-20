# FPSO Location Processing - Quick Reference

## What Was Done

Successfully processed **FPSO Guanabara** from the consolidated FPSO table:

### 1. Location Details
- **FPSO**: Guanabara (Petrobras)
- **Field**: Mero (Pre-salt, Santos Basin)
- **Coordinates**: -24.58366°S, 42.25627°W
- **Start Date**: January 1, 2022
- **Asset ID**: `FPSO-BR-MERO-001`
- **Riser ID**: `RISER-PROD-01` (sample riser)

### 2. Registered in System
```
✓ Location registered at:
  data/reference/assets/asset_id=FPSO-BR-MERO-001/
    risers/riser_id=RISER-PROD-01/
      location_version=v20251229-001/
```

### 3. Region Configuration
- **Policy**: `BRAZIL_DEFAULT`
- **Provider**: Copernicus Global Wave Reanalysis
- **Optimized for**: South Atlantic / Santos Basin

## Next Steps

### Option 1: Fetch Wave Data Now

```bash
# Configure Copernicus credentials first
cp .env.example .env
# Edit .env: Add COPERNICUS_USERNAME and COPERNICUS_PASSWORD

# Fetch 2 years of wave data (2022-2023)
wave-data fetch \
  --asset-id FPSO-BR-MERO-001 \
  --riser-id RISER-PROD-01 \
  --region brazil \
  --start-date 2022-01-01 \
  --end-date 2023-12-31 \
  --upload-to-s3
```

**Expected Duration**: ~5-15 minutes (depends on Copernicus API)

### Option 2: Test with LocalStack (No Copernicus Needed)

```bash
# Start LocalStack
docker-compose up -d

# Enable LocalStack in .env
echo "USE_LOCALSTACK=true" >> .env

# The location is already registered
# You can test S3 operations:
python examples/test_s3_storage.py
```

### Option 3: Process All Santos Basin FPSOs

Edit `examples/process_fpso_location.py` and uncomment the last line:

```python
# Uncomment this line:
batch_process_santos_basin_fpsos()
```

Then run:
```bash
python examples/process_fpso_location.py
```

This will register:
- FPSO Guanabara (Mero)
- FPSO Sepetiba (Mero)
- FPSO Marechal Duque de Caxias (Mero)
- FPSO Alexandre de Gusmão (Mero)
- FPSO Carioca (Sépia)

## Customization for Your Use Case

### Adding Multiple Risers

```python
# For multiple risers on same FPSO
risers = ["RISER-PROD-01", "RISER-PROD-02", "RISER-INJ-01", "RISER-GAS-01"]

for riser_id in risers:
    location = AssetLocation(
        asset_id="FPSO-BR-MERO-001",
        riser_id=riser_id,
        lat=-24.58366,
        lon=-42.25627,
        # ... other fields
    )
    location_manager.register_location(location)
```

### Adding Riser-Specific Metadata

Extend the location model with custom fields:

```python
# Add to location source field
source = json.dumps({
    "table": "Consolidated FPSO Table - Santos Basin",
    "riser_type": "production",
    "top_angle": "15deg",
    "touchdown_zone": "TZ-001",
    "pipe_diameter": "10in",
    "supplier": "TechnipFMC",  # if known
})
```

### Processing Norwegian FPSOs

```python
# For Norne FPSO (Norwegian Sea)
location = AssetLocation(
    asset_id="FPSO-NO-NORNE-001",
    riser_id="RISER-PROD-01",
    lat=66.02896,
    lon=8.08825,
    location_valid_from=datetime(1997, 1, 1),
    # ... other fields
)

# Fetch with Norwegian region policy
wave-data fetch \
  --asset-id FPSO-NO-NORNE-001 \
  --riser-id RISER-PROD-01 \
  --region northsea \  # Uses Copernicus NWS (higher resolution)
  --start-date 1997-01-01 \
  --end-date 2024-12-31
```

## Data Output

After fetching wave data, you'll have:

### Location Data (Parquet)
```
data/reference/assets/asset_id=FPSO-BR-MERO-001/risers/riser_id=RISER-PROD-01/
  location_version=v20251229-001/
    ├── location.parquet          # Location data
    ├── manifest/
    │   └── location_manifest.json  # Metadata
    └── checksums/
        └── sha256sums.txt          # Integrity checks
```

### Wave Data (NetCDF)
```
data/raw/source=metocean/provider=copernicus_global/
  asset_id=FPSO-BR-MERO-001/riser_id=RISER-PROD-01/
    coverage_start=2022-01-01/coverage_end=2023-12-31/
      ├── original/
      │   └── wave_data.nc          # NetCDF with Hs, Tp, Dir, partitions
      ├── manifest/
      │   └── dataset_manifest.json # Complete provenance
      └── checksums/
          └── sha256sums.txt
```

### Loading in Python

```python
import xarray as xr
import pandas as pd

# Load wave data
ds = xr.open_dataset("data/raw/.../wave_data.nc")
hs = ds.VHM0  # Significant wave height
tp = ds.VTM10  # Mean wave period
direction = ds.VMDR  # Mean direction

# Load location
location_df = pd.read_parquet("data/reference/.../location.parquet")
print(location_df)
```

## Important Notes for Santos Basin Pre-salt

1. **Water Depth**: 2,000-2,200m typical → Long flexible risers
2. **Distance**: ~300km offshore → Important for marine operations
3. **Wave Climate**: Swell-dominated South Atlantic
4. **Seasonal**: Austral summer (Dec-Mar) vs winter (Jun-Sep)
5. **Fatigue Critical**: Wave-induced bending at touchdown zone

## Troubleshooting

**Issue**: "Copernicus credentials not configured"
- **Solution**: See [docs/credentials_guide.md](../docs/credentials_guide.md#1-copernicus-marine-service-credentials)

**Issue**: "Location already registered"
- **Solution**: Versions are unique. Use a different version or update existing

**Issue**: "Wave data extraction timeout"
- **Solution**: Copernicus can be slow during peak hours. Try again or reduce time range

## Resources

- **Consolidated FPSO Table**: [docs/fps_locations.md](fps_locations.md)
- **Credentials Guide**: [docs/credentials_guide.md](credentials_guide.md)
- **Spec Documentation**: [docs/spec.md](spec.md)
- **Example Script**: [examples/process_fpso_location.py](../examples/process_fpso_location.py)
