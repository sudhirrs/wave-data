# LocalStack Quick Start Guide

Get up and running with local S3 development in under 5 minutes.

## Prerequisites

- Docker and Docker Compose installed
- Python virtual environment activated
- **No AWS credentials needed** - LocalStack uses dummy credentials!

## Step 1: Start LocalStack

```bash
# Start LocalStack
docker-compose up -d

# Verify it's running
curl http://localhost:4566/_localstack/health
```

Or use the setup script:

```bash
./scripts/setup_localstack.sh
```

## Step 2: Configure Environment

Create a `.env` file:

```bash
cp .env.example .env
```

Enable LocalStack in `.env`:

```bash
# LocalStack Configuration
USE_LOCALSTACK=true
LOCALSTACK_ENDPOINT=http://localhost:4566

# AWS credentials (dummy values for LocalStack)
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
AWS_REGION=us-east-1
S3_BUCKET=wave-data-acquisition
```

## Step 3: Verify Configuration

```bash
wave-data config
```

Should show:
```
🐳 LocalStack (Development Mode):
  Enabled: ✓
  Endpoint: http://localhost:4566
```

## Step 4: Test S3 Storage

```bash
python examples/test_s3_storage.py
```

This will:
- ✓ Create bucket automatically
- ✓ Upload a test file
- ✓ List objects
- ✓ Download the file
- ✓ Clean up

## Step 5: Use in Your Workflow

### Upload datasets to S3

```bash
wave-data fetch \
  --asset-id FPSO-BR-001 \
  --riser-id RISER-A \
  --region brazil \
  --start-date 2020-01-15 \
  --end-date 2020-01-31 \
  --upload-to-s3
```

### List datasets in S3

```python
from wave_data_acquisition.storage import S3StorageManager

storage = S3StorageManager()
datasets = storage.list_datasets(asset_id="FPSO-BR-001")

for ds in datasets:
    print(f"{ds['dataset_id']}: {ds['s3_key']}")
```

## Using AWS CLI with LocalStack

```bash
# Install awscli-local (already in dev dependencies)
pip install awscli-local

# List buckets
awslocal s3 ls

# List objects
awslocal s3 ls s3://wave-data-acquisition/

# Download a file
awslocal s3 cp s3://wave-data-acquisition/test/file.txt ./
```

## Switching to Production AWS

When ready to use real AWS:

1. Update `.env`:
   ```bash
   USE_LOCALSTACK=false
   AWS_ACCESS_KEY_ID=your_real_key
   AWS_SECRET_ACCESS_KEY=your_real_secret
   ```

2. Create S3 bucket in AWS:
   ```bash
   aws s3 mb s3://your-production-bucket
   ```

3. Done! Code works the same way.

## Troubleshooting

### LocalStack not responding

```bash
# Check status
docker-compose ps

# View logs
docker-compose logs -f localstack

# Restart
docker-compose restart localstack
```

### Connection refused

Wait a few seconds for LocalStack to fully start, then test:

```bash
curl http://localhost:4566/_localstack/health
```

### Reset everything

```bash
# Stop and remove containers
docker-compose down

# Remove persisted data
rm -rf localstack-data/

# Start fresh
docker-compose up -d
./scripts/setup_localstack.sh
```

## What LocalStack Provides

✅ **Full S3 API** - Upload, download, list, delete  
✅ **No AWS costs** - Everything runs locally  
✅ **Fast iteration** - No network latency  
✅ **Isolated testing** - Safe to experiment  
✅ **Data persistence** - Optional volume mounts  

## Next Steps

- Read [docs/localstack_setup.md](localstack_setup.md) for detailed documentation
- Explore [examples/test_s3_storage.py](../examples/test_s3_storage.py)
- Integrate S3 storage into your data pipelines
