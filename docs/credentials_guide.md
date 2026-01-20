# Credentials Acquisition Guide

This guide provides step-by-step instructions for obtaining credentials for all services used by the wave data acquisition system.

## Overview

The system requires credentials for:
1. **Copernicus Marine Service** (Required for wave data)
2. **Copernicus Climate Data Store** (Optional, for ERA5 data)
3. **AWS S3** (Optional, for production storage)

---

## 1. Copernicus Marine Service Credentials

**Required for:** Fetching wave data from Copernicus Marine products (primary data source)

### Step 1: Create Account

1. Go to https://marine.copernicus.eu/
2. Click **"Login/Register"** in the top right
3. Select **"Register"**
4. Fill in the registration form:
   - Email address
   - Password
   - First/Last name
   - Organization (can be personal/university/company)
   - Country
5. Accept the Terms and Conditions
6. Click **"Register"**

### Step 2: Verify Email

1. Check your email for verification link
2. Click the link to verify your account
3. Log in with your credentials

### Step 3: Accept Data License

1. After logging in, go to **"My Account"** → **"Data Access"**
2. Read and accept the **Copernicus Marine Service License**
3. This grants access to download data

### Step 4: Get Your Credentials

Your credentials are:
- **Username**: Your registered email address
- **Password**: The password you created

### Step 5: Configure in .env

```bash
COPERNICUS_USERNAME=your.email@example.com
COPERNICUS_PASSWORD=your_password_here
```

### Test Your Credentials

```bash
# Test login via CLI
copernicusmarine login \
  --username your.email@example.com \
  --password your_password

# Or test with the app
wave-data config
# Should show: Copernicus: ✓
```

### Products You'll Access

- **Global Wave Reanalysis** (`cmems_mod_glo_wav_my_0.2deg_PT3H-i`)
  - For Brazil offshore installations
  - Global coverage, 0.2° resolution
  
- **NWS Shelf Wave Reanalysis** (`cmems_mod_nws_wav_rean_my_hourly`)
  - For Norwegian North Sea installations
  - Higher resolution (~7km)

### Troubleshooting

**Issue**: "Invalid credentials" error
- **Solution**: Double-check email and password, ensure account is verified

**Issue**: "Access denied to product"
- **Solution**: Log in to web portal and accept data license again

**Issue**: "Account not activated"
- **Solution**: Check email for verification link

### Data Access Limits

- **Free tier**: Unlimited downloads for research/operational use
- **Data retention**: Historical data from 1993+ available
- **API limits**: Reasonable use policy (no hard limits for typical usage)

---

## 2. Copernicus Climate Data Store (CDS) Credentials

**Required for:** ERA5 wave data (alternative/backup source)

### Step 1: Create CDS Account

1. Go to https://cds.climate.copernicus.eu/
2. Click **"Login/Register"** in top right
3. Click **"Register"**
4. Fill in registration form:
   - Email
   - Password
   - First/Last name
   - Country
   - Usage category (Research, Commercial, Education)
5. Click **"Register"**

### Step 2: Verify Email

1. Check email for verification link
2. Click link to activate account
3. Log in to CDS portal

### Step 3: Accept License

1. Navigate to any dataset page (e.g., ERA5 reanalysis)
2. Read and accept the **Copernicus Climate Data Store License**
3. Accept any product-specific terms

### Step 4: Get Your API Key

1. Log in to https://cds.climate.copernicus.eu/
2. Click on your **username** (top right) → **"User profile"**
3. Scroll down to **"API key"** section
4. You'll see:
   ```
   url: https://cds.climate.copernicus.eu/api/v2
   key: YOUR-UID:YOUR-API-KEY
   ```
5. Copy the API key (format: `12345:abcdef12-3456-7890-abcd-ef1234567890`)

### Step 5: Configure in .env

```bash
CDS_API_KEY=12345:abcdef12-3456-7890-abcd-ef1234567890
CDS_URL=https://cds.climate.copernicus.eu/api/v2
```

### Alternative Configuration

You can also create `~/.cdsapirc`:

```bash
# Create config file
cat > ~/.cdsapirc << EOF
url: https://cds.climate.copernicus.eu/api/v2
key: YOUR-UID:YOUR-API-KEY
EOF
```

### Test Your Credentials

```python
# Test with Python
import cdsapi

c = cdsapi.Client()
# Should connect without errors

# Or test with the app
wave-data config
# Should show: CDS (ERA5): ✓
```

### Products You'll Access

- **ERA5 hourly single levels** (wave parameters)
- **ERA5 wave parameters** (significant wave height, period, direction)
- Coverage: 1940 to present (5 days behind real-time)

### Troubleshooting

**Issue**: "Invalid API key"
- **Solution**: Copy the full key including UID (format: `UID:KEY`)

**Issue**: "403 Forbidden"
- **Solution**: Accept license terms for ERA5 products on the website

**Issue**: "Queue timeout"
- **Solution**: CDS can be slow during peak hours; requests are queued

### Data Access Limits

- **Free tier**: Unlimited downloads
- **Queue system**: Requests processed in order during high load
- **Typical wait**: Seconds to minutes for ready-made products
- **Large requests**: May take longer (hourly → wait in queue)

---

## 3. AWS S3 Credentials

**Required for:** Production S3 storage (optional for development with LocalStack)

### Option A: AWS IAM User (Recommended)

#### Step 1: Create AWS Account

1. Go to https://aws.amazon.com/
2. Click **"Create an AWS Account"**
3. Follow signup process:
   - Email and password
   - Account name
   - Contact information
   - Payment information (credit card required)
4. Complete verification (phone and card)

#### Step 2: Create IAM User

1. Log in to AWS Console: https://console.aws.amazon.com/
2. Navigate to **IAM** service (search in top bar)
3. Click **"Users"** → **"Add users"**
4. Enter username (e.g., `wave-data-service`)
5. Select **"Access key - Programmatic access"**
6. Click **"Next: Permissions"**

#### Step 3: Attach Permissions

Choose one of these approaches:

**Approach 1: Attach S3 policy directly**
1. Click **"Attach existing policies directly"**
2. Search for `AmazonS3FullAccess`
3. Check the box next to it
4. Click **"Next: Tags"**

**Approach 2: Create custom policy (more secure)**
1. Click **"Attach existing policies directly"**
2. Click **"Create policy"**
3. Select **"JSON"** tab
4. Paste this policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket",
        "s3:GetBucketLocation"
      ],
      "Resource": "arn:aws:s3:::wave-data-acquisition"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::wave-data-acquisition/*"
    }
  ]
}
```
5. Click **"Next: Tags"** → **"Next: Review"**
6. Name: `WaveDataS3Policy`
7. Click **"Create policy"**
8. Go back to user creation and attach the new policy

#### Step 4: Get Credentials

1. Click **"Next: Tags"** (add tags if desired)
2. Click **"Next: Review"**
3. Click **"Create user"**
4. **IMPORTANT**: Save credentials shown:
   - **Access key ID**: `AKIAIOSFODNN7EXAMPLE`
   - **Secret access key**: `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY`
5. Click **"Download .csv"** (recommended backup)
6. Click **"Close"**

⚠️ **Warning**: Secret key is shown only once! Save it securely.

#### Step 5: Create S3 Bucket

```bash
# Using AWS CLI
aws s3 mb s3://wave-data-acquisition --region us-east-1

# Or via Console:
# 1. Go to S3 service
# 2. Click "Create bucket"
# 3. Enter name: wave-data-acquisition
# 4. Select region: us-east-1
# 5. Leave defaults, click "Create bucket"
```

#### Step 6: Configure in .env

```bash
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1
S3_BUCKET=wave-data-acquisition
USE_LOCALSTACK=false
```

### Option B: AWS Organizations/Enterprise

If you're part of an organization with existing AWS:

1. Contact your **AWS administrator**
2. Request:
   - IAM user or role for wave data service
   - S3 bucket creation or access to existing bucket
   - Permissions: S3 read/write for specific bucket
3. Administrator will provide:
   - Access Key ID
   - Secret Access Key
   - Bucket name
   - Region

### Option C: AWS CLI Profiles

If you have multiple AWS accounts:

```bash
# Configure a named profile
aws configure --profile wave-data
# Enter: Access Key ID, Secret Key, Region, Output format

# Use profile in .env
AWS_PROFILE=wave-data
```

### Test Your Credentials

```bash
# Test AWS CLI access
aws s3 ls s3://wave-data-acquisition/

# Test with the app
wave-data config
# Should show: AWS: ✓

# Test upload
python examples/test_s3_storage.py
```

### Troubleshooting

**Issue**: "Invalid credentials"
- **Solution**: Double-check access key and secret key (no extra spaces)

**Issue**: "Access Denied" to S3
- **Solution**: Verify IAM policy includes S3 permissions for your bucket

**Issue**: "Bucket does not exist"
- **Solution**: Create bucket first: `aws s3 mb s3://your-bucket-name`

**Issue**: "Region mismatch"
- **Solution**: Ensure bucket region matches AWS_REGION in .env

### AWS Costs

- **S3 Storage**: ~$0.023 per GB/month (Standard storage)
- **Data transfer**: First 1 GB/month free, then ~$0.09/GB
- **Requests**: PUT ~$0.005 per 1000 requests
- **Typical usage**: $1-10/month for moderate datasets

### Security Best Practices

1. **Never commit credentials** to git (use .env, which is gitignored)
2. **Use IAM users**, not root account
3. **Rotate keys** periodically (every 90 days)
4. **Minimum permissions** (least privilege principle)
5. **Enable MFA** on AWS account
6. **Monitor usage** via AWS CloudWatch

---

## Configuration Summary

Once you have all credentials, your `.env` should look like:

```bash
# Copernicus Marine (Required)
COPERNICUS_USERNAME=your.email@example.com
COPERNICUS_PASSWORD=your_copernicus_password

# CDS / ERA5 (Optional - backup data source)
CDS_API_KEY=12345:abcdef12-3456-7890-abcd-ef1234567890

# AWS S3 (Optional - use LocalStack for dev)
USE_LOCALSTACK=false  # true for local dev
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1
S3_BUCKET=wave-data-acquisition

# LocalStack (Development only)
# USE_LOCALSTACK=true
# LOCALSTACK_ENDPOINT=http://localhost:4566
```

## Verification Checklist

Run this to verify all credentials:

```bash
wave-data config
```

Expected output:
```
⚙️  Configuration:
  ...
  Credentials:
    Copernicus: ✓
    CDS (ERA5): ✓
    AWS: ✓
```

## Getting Help

- **Copernicus Marine**: https://marine.copernicus.eu/contact
- **CDS Support**: https://support.ecmwf.int/
- **AWS Support**: https://aws.amazon.com/support/

## Quick Links

- **Copernicus Marine Registration**: https://marine.copernicus.eu/register
- **CDS Registration**: https://cds.climate.copernicus.eu/user/register
- **AWS Free Tier**: https://aws.amazon.com/free/
- **AWS IAM Console**: https://console.aws.amazon.com/iam/
