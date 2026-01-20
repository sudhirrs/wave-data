# Getting Started Guide

## 1. Setup

### Install Dependencies

```bash
# Virtual environment already created with uv
source .venv/bin/activate

# Dependencies should be installed, verify with:
wave-data --version
```

### Configure Credentials

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your credentials
nano .env
```

**Need credentials?** See the detailed [Credentials Acquisition Guide](credentials_guide.md) for step-by-step instructions:

- **Copernicus Marine** (Required): Free registration at https://marine.copernicus.eu
  - 5 minutes to set up
  - Provides access to global and regional wave data
  
- **AWS S3** (Optional): For production storage, or use LocalStack for free local dev
  - See [LocalStack Quick Start](localstack_quickstart.md) for local development
  - See [Credentials Guide](credentials_guide.md#3-aws-s3-credentials) for AWS setup
  
- **CDS / ERA5** (Optional): Alternative data source at https://cds.climate.copernicus.eu
  - Free API key
  - Backup for historical data

## 2. Register Asset Locations

Before fetching wave data, register the installation locations:

```bash
# Brazil example
wave-data location register \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --lat -23.5 \
  --lon -42.3 \
  --installation-date 2020-01-15 \
  --source "engineering_drawing" \
  --approved-by "John Smith"

# Norwegian North Sea example
wave-data location register \
  --asset-id PLATFORM-NO-001 \
  --riser-id RISER-B \
  --lat 59.5 \
  --lon 2.5 \
  --installation-date 2018-06-01 \
  --source "survey_data"
```

Verify registration:
```bash
wave-data location list
```

## 3. Fetch Wave Data

### Brazil Offshore

Uses Copernicus Global wave reanalysis by default:

```bash
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2024-12-31
```

### Norwegian North Sea

Uses Copernicus NWS shelf reanalysis (higher resolution):

```bash
wave-data fetch \
  --asset-id PLATFORM-NO-001 \
  --riser-id RISER-B \
  --region northsea \
  --start-date 2018-06-01 \
  --end-date 2024-12-31
```

### Advanced Options

```bash
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2020-12-31 \
  --extraction-method bilinear \
  --no-partitions  # Skip wind-sea/swell partitions
```

## 4. List and Inspect Datasets

```bash
# List all datasets
wave-data datasets list

# Filter by asset
wave-data datasets list --asset-id FPSO-BR-001

# Filter by asset and riser
wave-data datasets list --asset-id FPSO-BR-001 --riser-id RISER-A
```

## 5. Access Retrieved Data

Data is organized in the local `data/` directory:

```
data/
├── raw/source=metocean/
│   ├── provider=copernicus_global/
│   │   └── asset_id=FPSO-BR-001/
│   │       └── riser_id=RISER-A/
│   │           └── coverage_start=2020-01-15/
│   │               └── coverage_end=2024-12-31/
│   │                   ├── original/wave_data.nc
│   │                   ├── manifest/dataset_manifest.json
│   │                   └── checksums/sha256sums.txt
│   └── provider=copernicus_nws/
│       └── asset_id=PLATFORM-NO-001/
│           └── ...
└── reference/assets/
    └── asset_id=FPSO-BR-001/
        └── risers/
            └── riser_id=RISER-A/
                └── location_version=v20231201-001/
                    ├── location.parquet
                    ├── manifest/location_manifest.json
                    └── checksums/sha256sums.txt
```

## 6. Load Data in Python

```python
import xarray as xr
import pandas as pd
import json

# Load wave data
ds = xr.open_dataset("data/raw/source=metocean/provider=copernicus_global/.../original/wave_data.nc")

# Access variables
hs = ds.VHM0  # Significant wave height
tp = ds.VTM10  # Mean wave period
direction = ds.VMDR  # Mean wave direction

# Load manifest
with open("data/raw/.../manifest/dataset_manifest.json") as f:
    manifest = json.load(f)
    print(f"Provider: {manifest['provider']}")
    print(f"Completeness: {manifest['temporal_coverage']['completeness_pct']:.1f}%")

# Load location
location_df = pd.read_parquet("data/reference/assets/.../location.parquet")
```

## 7. Run Example Script

```bash
python examples/example_workflow.py
```

## Troubleshooting

### Copernicus Authentication Issues

If you get authentication errors:

1. Verify credentials in `.env`
2. Test manually:
   ```bash
   copernicusmarine login --username YOUR_USERNAME --password YOUR_PASSWORD
   ```

### Missing Data

Check the quality control summary in the manifest:
```bash
jq .quality_control data/raw/.../manifest/dataset_manifest.json
```

### Dataset Not Found

- Ensure location is registered first: `wave-data location list`
- Check the data directory exists: `ls -la data/`

## Next Steps

- See [docs/spec.md](spec.md) for detailed specification
- Integrate with OrcaFlex workflows
- Set up automated scheduled fetches
- Configure S3 upload for shared storage
