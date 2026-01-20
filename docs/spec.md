Below is a **draft spec** you can to implement **wave data acquisition jobs** (open datasets) and the **separate “flexible pipe location dataset” preparation spec**. It’s written to support **Brazil** and the **Norwegian North Sea**, with **historical coverage starting at installation date** and evolvable to add more regions/providers later.

---

# Spec A — Wave (Metocean) Data Acquisition for Flexible Pipe Riser Fatigue

## A1. Purpose

Provide standardized, versioned wave datasets for each flexible pipe installation to support:

* OrcaFlex boundary conditions / sea-state reconstruction
* Fatigue damage calculations (rainflow/Miner’s rule workflows)
* Reproducible engineering sign-off with traceable inputs

## A2. Scope

* Regions: **Brazil offshore** and **North Sea (Norway sector / broader NWS shelf as needed)**
* Time horizon: from **installation date** → present (and optionally + ongoing daily updates)
* Output: time-series wave parameters and (optionally) spectral partitions, stored as dataset packages in S3 with manifest + checksums.

## A3. Supported Open Data Sources (Provider Strategy)

### A3.1 Primary default (Global, long-horizon; Brazil + fallback for North Sea)

**Copernicus Marine global multiyear wave product** (integrated parameters computed from full spectrum, includes partitions) ([documentation.marine.copernicus.eu][1])
Use for:

* Brazil (most cases)
* North Sea when high-res shelf product is not required/available for period

### A3.2 High-resolution North Sea / NWS shelf (preferred for Norway/North Sea)

**Copernicus Marine “Atlantic–European North West Shelf” wave reanalysis** (WW3-based, shelf configuration) ([data.marine.copernicus.eu][2])
Use for:

* Norwegian North Sea installations (higher spatial resolution than global)
* Nearshore / shelf dynamics sensitivity

### A3.3 Alternative / backstop global source (if Copernicus access constrained)

**ERA5 wave products via Copernicus Climate Data Store API** (reanalysis, long history; careful with grid/format constraints) ([confluence.ecmwf.int][3])
Use for:

* Backfill before Copernicus product start date if needed
* Cross-validation / secondary source

### A3.4 Optional operational model (forecasts / near-real-time)

NOAA WAVEWATCH III distribution (useful for operational wave context; not a reanalysis-quality historical source for all needs) ([polar.ncep.noaa.gov][4])

> **Provider selection rule:**
>
> * **Norwegian North Sea:** prefer **NWS shelf reanalysis** where coverage matches; else fall back to **Copernicus global**.
> * **Brazil:** default to **Copernicus global**; optionally ERA5 as secondary/backfill.

---

## A4. Required Wave Variables (Minimum set)

Minimum parameters per timestamp (hourly recommended):

* **Significant wave height (Hs)**
* **Wave direction (Dir)** (mean direction or direction at peak; must specify which)
* **Mean wave period** (e.g., Tm) and/or **peak period (Tp)** (explicitly name the definition)

Preferred additional parameters (if available in chosen product):

* Wind-sea vs swell partitions (heights, periods, directions) ([documentation.marine.copernicus.eu][1])
* Stokes drift (if needed for advanced coupling)
* Quality flags / provider QC indicators

> If you plan to build spectral sea states in OrcaFlex, check whether the chosen dataset provides wave spectra or only integrated parameters. Some Copernicus products explicitly include integrated parameters and partitions; shelf forecast products describe integration from 2D spectra. ([data.marine.copernicus.eu][5])

---

## A5. Temporal & Spatial Resolution Requirements

* Target: **hourly** where available (good compromise for fatigue reconstruction)
* Time coverage:

  * `start_time = installation_date (00:00 UTC)`
  * `end_time = min(now - dataset_latency, requested_end)`
* Spatial extraction:

  * Default: **point extraction** at asset/riser location (lat/lon)
  * Optional: **small bounding box** (e.g., 0.25° x 0.25°) for sensitivity studies

---

## A6. Inputs to Retrieval Job

Each job is parameterized by:

* `asset_id` (FPSO / field / project key)
* `riser_id` (or flexible pipe ID)
* `installation_date` (UTC date)
* `location_ref` (pointer to location dataset record; see Spec B)
* `region_policy` (`BRAZIL_DEFAULT`, `NORTHSEA_DEFAULT`)
* `provider_override` (optional)
* `time_end_override` (optional; e.g., for historical runs)

---

## A7. Processing Rules

### A7.1 Extraction

* Extract the nearest grid cell or interpolate (define method):

  * Default: **nearest-neighbor** (traceable, less “invented” data)
  * Optional: bilinear interpolation (flagged in manifest)

### A7.2 Time handling

* Preserve `event_time` exactly as provided by source (UTC)
* Maintain `ingest_time` (when your platform retrieved it)

### A7.3 Dataset package formation

Wave data is stored as an immutable “package” with:

* payload files (NetCDF/Parquet)
* `dataset_manifest.json`
* `checksums.sha256`
* `attribution.json` (especially Copernicus/ERA5 licensing metadata)

---

## A8. Output Format & Storage (S3)

Write packages to:

```
s3://<bucket>/raw/source=metocean/
  provider=<copernicus|era5|noaa>/
    dataset_id=<provider_product_id>/
      dataset_version=<provider_version_or_retrieval_tag>/
        asset_id=<...>/riser_id=<...>/
          coverage_start=YYYY-MM-DD/coverage_end=YYYY-MM-DD/
            original/<files>
            manifest/dataset_manifest.json
            checksums/sha256sums.txt
```

Curated extraction (optional, query-friendly):

* daily/monthly Parquet in `s3://.../curated/signal=metocean/...`

---

## A9. Manifest Contract (dataset_manifest.json)

At minimum:

* identifiers: `asset_id`, `riser_id`, `provider`, `product_id`, `product_version`
* coverage: `start_time`, `end_time`, timezone (UTC)
* spatial: `lat`, `lon`, `method` (nearest/bilinear), `grid_resolution`
* variables list with definitions (e.g., Hs, Tp vs Tm, direction convention)
* provenance: request parameters, retrieval tool version, checksum list
* QC summary: missing fraction, time gaps, suspicious values (optional)

---

## A10. Scheduling & Automation

* Trigger on: `AssetRegistered` and/or `PipeInstalled`
* Backfill workflow:

  * Retrieve `installation_date → (now - latency)`
* Ongoing workflow:

  * Daily/weekly incremental updates (append new time windows)
* Idempotency:

  * A job is uniquely identified by `(asset_id, riser_id, provider, product_id, coverage_start, coverage_end, extraction_method)`

---

## A11. Validation & Acceptance Criteria

* Completeness:

  * ≥ 99% timestamps present for requested range (or gap report)
* Range sanity:

  * Hs ≥ 0, Tp/Tm within expected ocean bounds, direction within [0, 360)
* Consistency:

  * monotonic timestamps
  * no duplicate timestamps after merge
* Reproducibility:

  * same request + same provider version produces identical checksums

---

# Spec B — Flexible Pipe Location Dataset Preparation

## B1. Purpose

Provide the authoritative, versioned location reference used to:

* drive wave data extraction (point/bbox)
* join wave data with MRU/process data time windows
* support relocation or configuration changes (if assets move or risers are reconfigured)

## B2. Scope

* Regions: Brazil offshore, Norwegian North Sea
* Entities:

  * `asset_id` (FPSO/installation)
  * `riser_id` / `flexible_pipe_id`
  * optionally `touchdown_zone_id`, `hangoff_id`, “hotspot station” if required for fatigue modeling

## B3. Data model (minimum)

Each record should contain:

* `asset_id`
* `riser_id` / `flexible_pipe_id`
* `location_type`:

  * `STATIC_POINT` (single lat/lon)
  * `TIME_VARYING` (lat/lon changes with time; e.g., FPSO drift/offset model)
* `lat`, `lon` (WGS84)
* `location_valid_from`, `location_valid_to` (UTC)
* `uncertainty_radius_m` (important for sensitivity)
* `source` (engineering drawing / survey / GIS / ops)
* `location_version` (semantic version or date-based)
* `approval` (who approved, when)

## B4. Preparation workflow

1. **Ingest source location inputs** (prepared separately by engineering/GIS)
2. Normalize to WGS84 lat/lon + UTC validity windows
3. Validate:

   * lat/lon within region bounding boxes (Brazil offshore / North Sea)
   * required keys present (asset_id+riser_id)
   * no overlapping validity windows for the same riser unless explicitly allowed
4. Publish as a versioned dataset package:

   * `reference/assets/.../location_version=.../location.parquet`
   * manifest + checksums

## B5. Output storage (S3)

```
s3://<bucket>/reference/assets/
  asset_id=<...>/
    risers/
      riser_id=<...>/
        location_version=<vYYYY-MM-DD>/
          location.parquet
          manifest/location_manifest.json
          checksums/sha256sums.txt
```

## B6. Contract with Wave Retrieval Jobs

Wave retrieval jobs must:

* resolve the **current approved location_version** for the time range requested
* record the **exact location_version** used in the wave dataset manifest
* if location changes (new version), trigger a new wave extraction package or mark for re-extraction

---

## Regional notes (Brazil + North Sea)

* North Sea: prioritize shelf-resolution datasets (NWS products) when available for better coastal/shelf fidelity. ([data.marine.copernicus.eu][2])
* Brazil: global multiyear hindcast/reanalysis products are often the practical baseline; build the system so you can swap in higher-res regional products later without changing the data contract. ([documentation.marine.copernicus.eu][1])

---

If you want, next I can produce:

* a **provider policy table** (Brazil vs North Sea → which dataset IDs, resolutions, latency assumptions),
* a concrete **`dataset_manifest.json` schema** and **`location_manifest.json` schema**, and
* a Step Functions-style **workflow definition** for “AssetRegistered → retrieve wave backfill”.

[1]: https://documentation.marine.copernicus.eu/PUM/CMEMS-GLO-PUM-001-032.pdf?utm_source=chatgpt.com "PRODUCT USER MANUAL - Copernicus"
[2]: https://data.marine.copernicus.eu/product/NWSHELF_REANALYSIS_WAV_004_015/description?utm_source=chatgpt.com "Atlantic- European North West Shelf- Wave Physics Reanalysis"
[3]: https://confluence.ecmwf.int/display/CKB/How%2Bto%2Bdownload%2BERA5?utm_source=chatgpt.com "How to download ERA5 - Copernicus Knowledge Base - ECMWF Confluence Wiki"
[4]: https://polar.ncep.noaa.gov/waves/ensemble/download.shtml?utm_source=chatgpt.com "WAVEWATCH III Model Data Access - National Oceanic and Atmospheric ..."
[5]: https://data.marine.copernicus.eu/product/NWSHELF_ANALYSISFORECAST_WAV_004_014/description?utm_source=chatgpt.com "Atlantic - European North West Shelf - Ocean Wave Analysis and Forecast"
