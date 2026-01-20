Below are **concrete JSON schemas** you can use as the contract for:

* `dataset_manifest.json` (wave/metocean + also reusable for MRU/process datasets)
* `location_manifest.json` (the prepared location dataset used by the wave jobs)

They’re designed for **immutability, traceability, mixed ingestion modes, and reproducible fatigue runs**.

I’m giving:

1. **JSON Schema (Draft 2020-12 style)**
2. **A realistic example** for each

---

# 1) `dataset_manifest.json` — Schema

### File location convention

Stored alongside the dataset package, e.g.
`.../manifest/dataset_manifest.json`

### Schema (JSON Schema)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/dataset_manifest.schema.json",
  "title": "Dataset Manifest",
  "type": "object",
  "required": [
    "manifest_version",
    "dataset_id",
    "dataset_type",
    "region",
    "asset_scope",
    "time_coverage",
    "spatial_coverage",
    "provider",
    "variables",
    "storage",
    "provenance",
    "quality"
  ],
  "properties": {
    "manifest_version": { "type": "string", "pattern": "^v\\d+\\.\\d+$" },

    "dataset_id": {
      "type": "string",
      "description": "Stable ID for this dataset package instance (immutable).",
      "minLength": 8
    },

    "dataset_type": {
      "type": "string",
      "enum": [
        "metocean.wave",
        "metocean.wind",
        "metocean.current",
        "sensor.mru",
        "sensor.process"
      ]
    },

    "region": {
      "type": "string",
      "enum": ["BRAZIL", "NORTH_SEA_NORWAY", "NORTH_SEA_NWS", "OTHER"]
    },

    "policy": {
      "type": "object",
      "description": "Provider policy used to select the product.",
      "required": ["policy_id"],
      "properties": {
        "policy_id": { "type": "string" },
        "selection_reason": { "type": "string" },
        "latency_assumption_days": { "type": "integer", "minimum": 0 }
      },
      "additionalProperties": false
    },

    "asset_scope": {
      "type": "object",
      "required": ["asset_id"],
      "properties": {
        "asset_id": { "type": "string" },
        "riser_id": { "type": "string" },
        "flexible_pipe_id": { "type": "string" },
        "site_id": { "type": "string", "description": "Optional stable site/location key." }
      },
      "additionalProperties": false
    },

    "time_coverage": {
      "type": "object",
      "required": ["start_time_utc", "end_time_utc", "time_resolution", "event_time_field"],
      "properties": {
        "start_time_utc": { "type": "string", "format": "date-time" },
        "end_time_utc": { "type": "string", "format": "date-time" },
        "time_resolution": {
          "type": "string",
          "description": "E.g., PT1H for hourly.",
          "pattern": "^P(T\\d+[HMS])+$|^PT\\d+[HMS]$|^P\\d+D$"
        },
        "event_time_field": { "type": "string", "description": "Field name containing event time in payload files." },
        "time_zone": { "type": "string", "const": "UTC" }
      },
      "additionalProperties": false
    },

    "spatial_coverage": {
      "type": "object",
      "required": ["geometry_type", "crs", "extraction_method"],
      "properties": {
        "geometry_type": { "type": "string", "enum": ["POINT", "BBOX", "GRID"] },
        "crs": { "type": "string", "const": "WGS84" },

        "point": {
          "type": "object",
          "required": ["lat", "lon"],
          "properties": {
            "lat": { "type": "number", "minimum": -90, "maximum": 90 },
            "lon": { "type": "number", "minimum": -180, "maximum": 180 }
          },
          "additionalProperties": false
        },

        "bbox": {
          "type": "object",
          "required": ["min_lat", "min_lon", "max_lat", "max_lon"],
          "properties": {
            "min_lat": { "type": "number", "minimum": -90, "maximum": 90 },
            "min_lon": { "type": "number", "minimum": -180, "maximum": 180 },
            "max_lat": { "type": "number", "minimum": -90, "maximum": 90 },
            "max_lon": { "type": "number", "minimum": -180, "maximum": 180 }
          },
          "additionalProperties": false
        },

        "extraction_method": {
          "type": "string",
          "enum": ["NEAREST_GRID_POINT", "BILINEAR_INTERPOLATION", "PROVIDER_NATIVE_POINT"]
        },

        "grid_metadata": {
          "type": "object",
          "properties": {
            "spatial_resolution_deg": { "type": "number", "minimum": 0 },
            "grid_reference": { "type": "string" }
          },
          "additionalProperties": false
        },

        "location_dataset_ref": {
          "type": "object",
          "description": "Reference to the location dataset/version used for extraction.",
          "required": ["location_dataset_id", "location_version"],
          "properties": {
            "location_dataset_id": { "type": "string" },
            "location_version": { "type": "string" },
            "record_id": { "type": "string" }
          },
          "additionalProperties": false
        }
      },
      "additionalProperties": false
    },

    "provider": {
      "type": "object",
      "required": ["name", "product_id", "product_version", "access_method"],
      "properties": {
        "name": { "type": "string", "enum": ["COPERNICUS_MARINE", "ERA5_CDS", "NOAA_WW3", "OTHER"] },
        "product_id": { "type": "string" },
        "product_version": { "type": "string" },
        "access_method": { "type": "string", "enum": ["API", "BULK_DOWNLOAD", "MANUAL_UPLOAD"] },
        "license": { "type": "string" },
        "attribution_required": { "type": "boolean" }
      },
      "additionalProperties": false
    },

    "variables": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["name", "description", "unit", "definition", "nullable"],
        "properties": {
          "name": { "type": "string" },
          "description": { "type": "string" },
          "unit": { "type": "string" },
          "definition": { "type": "string", "description": "E.g., Hs is significant wave height; Tp is peak period." },
          "nullable": { "type": "boolean" },
          "convention": { "type": "string", "description": "For direction: coming-from/going-to, degrees true, etc." }
        },
        "additionalProperties": false
      }
    },

    "storage": {
      "type": "object",
      "required": ["s3_bucket", "s3_prefix", "payload_files", "checksums_file"],
      "properties": {
        "s3_bucket": { "type": "string" },
        "s3_prefix": { "type": "string" },
        "payload_files": {
          "type": "array",
          "items": { "type": "string" }
        },
        "checksums_file": { "type": "string" },
        "manifest_path": { "type": "string" }
      },
      "additionalProperties": false
    },

    "provenance": {
      "type": "object",
      "required": ["created_at_utc", "created_by", "retrieval_job", "idempotency_key"],
      "properties": {
        "created_at_utc": { "type": "string", "format": "date-time" },
        "created_by": { "type": "string", "description": "Service or user principal." },

        "retrieval_job": {
          "type": "object",
          "required": ["job_name", "job_version", "run_id"],
          "properties": {
            "job_name": { "type": "string" },
            "job_version": { "type": "string" },
            "run_id": { "type": "string" },
            "code_artifact": { "type": "string", "description": "Container digest or git SHA." }
          },
          "additionalProperties": false
        },

        "idempotency_key": { "type": "string" },

        "source_inputs": {
          "type": "object",
          "properties": {
            "installation_date_utc": { "type": "string", "format": "date" },
            "requested_end_time_utc": { "type": "string", "format": "date-time" }
          },
          "additionalProperties": false
        },

        "transformations": {
          "type": "array",
          "description": "List of any transformations applied (should be minimal for raw).",
          "items": { "type": "string" }
        }
      },
      "additionalProperties": false
    },

    "quality": {
      "type": "object",
      "required": ["completeness", "gap_summary", "flags"],
      "properties": {
        "completeness": {
          "type": "object",
          "required": ["expected_points", "actual_points", "missing_fraction"],
          "properties": {
            "expected_points": { "type": "integer", "minimum": 0 },
            "actual_points": { "type": "integer", "minimum": 0 },
            "missing_fraction": { "type": "number", "minimum": 0, "maximum": 1 }
          },
          "additionalProperties": false
        },
        "gap_summary": {
          "type": "object",
          "properties": {
            "gap_count": { "type": "integer", "minimum": 0 },
            "max_gap_duration": { "type": "string", "description": "ISO 8601 duration like PT6H." }
          },
          "additionalProperties": false
        },
        "flags": {
          "type": "array",
          "items": {
            "type": "string",
            "enum": [
              "RAW",
              "CURATED",
              "MIXED_SOURCE",
              "INTERPOLATED",
              "LATE_ARRIVAL_INCLUDED",
              "SUSPECT_VALUES_PRESENT"
            ]
          }
        },
        "notes": { "type": "string" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

---

## 2) `dataset_manifest.json` — Example (North Sea, shelf reanalysis)

```json
{
  "manifest_version": "v1.0",
  "dataset_id": "ds_wave_FPSO123_R07_20250101_20251231_cmems_nws_v2026-01-05",
  "dataset_type": "metocean.wave",
  "region": "NORTH_SEA_NORWAY",
  "policy": {
    "policy_id": "NORTHSEA_DEFAULT_V1",
    "selection_reason": "NWS shelf wave reanalysis available for full coverage window; preferred over global due to shelf fidelity.",
    "latency_assumption_days": 75
  },
  "asset_scope": {
    "asset_id": "FPSO123",
    "riser_id": "R07",
    "flexible_pipe_id": "FP-7781"
  },
  "time_coverage": {
    "start_time_utc": "2025-01-01T00:00:00Z",
    "end_time_utc": "2025-12-31T23:00:00Z",
    "time_resolution": "PT1H",
    "event_time_field": "event_time_utc",
    "time_zone": "UTC"
  },
  "spatial_coverage": {
    "geometry_type": "POINT",
    "crs": "WGS84",
    "point": { "lat": 57.10, "lon": 2.20 },
    "extraction_method": "NEAREST_GRID_POINT",
    "grid_metadata": { "spatial_resolution_deg": 0.0833, "grid_reference": "NWS shelf grid" },
    "location_dataset_ref": {
      "location_dataset_id": "locset_flexpipes_v1",
      "location_version": "v2025-12-15",
      "record_id": "FPSO123_R07"
    }
  },
  "provider": {
    "name": "COPERNICUS_MARINE",
    "product_id": "NWS_WAVE_REANALYSIS",
    "product_version": "v2025.12",
    "access_method": "API",
    "license": "Copernicus Marine terms",
    "attribution_required": true
  },
  "variables": [
    {
      "name": "hs",
      "description": "Significant wave height",
      "unit": "m",
      "definition": "Hs",
      "nullable": false
    },
    {
      "name": "tp",
      "description": "Peak wave period",
      "unit": "s",
      "definition": "Tp (peak period)",
      "nullable": true
    },
    {
      "name": "dir_mean",
      "description": "Mean wave direction",
      "unit": "deg",
      "definition": "Mean direction",
      "nullable": true,
      "convention": "degrees true; direction waves are coming from"
    }
  ],
  "storage": {
    "s3_bucket": "flexpipe-data-prod",
    "s3_prefix": "raw/source=metocean/provider=copernicus/dataset_id=NWS_WAVE_REANALYSIS/dataset_version=v2025.12/asset_id=FPSO123/riser_id=R07/coverage_start=2025-01-01/coverage_end=2025-12-31/",
    "payload_files": [
      "original/wave_2025_hourly.parquet"
    ],
    "checksums_file": "checksums/sha256sums.txt",
    "manifest_path": "manifest/dataset_manifest.json"
  },
  "provenance": {
    "created_at_utc": "2026-01-05T03:20:11Z",
    "created_by": "svc-metocean-retrieval",
    "retrieval_job": {
      "job_name": "metocean_wave_retrieval",
      "job_version": "1.3.2",
      "run_id": "jobrun-9f4c2c1a",
      "code_artifact": "sha256:4d8f...container"
    },
    "idempotency_key": "FPSO123|R07|NWS_WAVE_REANALYSIS|2025-01-01|2025-12-31|NEAREST",
    "source_inputs": {
      "installation_date_utc": "2025-01-01",
      "requested_end_time_utc": "2026-01-01T00:00:00Z"
    },
    "transformations": [
      "grid_point_extraction:nearest",
      "format:parquet"
    ]
  },
  "quality": {
    "completeness": { "expected_points": 8760, "actual_points": 8754, "missing_fraction": 0.000685 },
    "gap_summary": { "gap_count": 2, "max_gap_duration": "PT3H" },
    "flags": ["RAW", "LATE_ARRIVAL_INCLUDED"],
    "notes": "Two short gaps; acceptable for fatigue with gap handling in curation stage."
  }
}
```

---

# 3) `location_manifest.json` — Schema

### File location convention

`.../manifest/location_manifest.json`

### Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/location_manifest.schema.json",
  "title": "Location Dataset Manifest",
  "type": "object",
  "required": [
    "manifest_version",
    "location_dataset_id",
    "location_version",
    "region",
    "records",
    "schema",
    "storage",
    "provenance",
    "quality"
  ],
  "properties": {
    "manifest_version": { "type": "string", "pattern": "^v\\d+\\.\\d+$" },
    "location_dataset_id": { "type": "string" },
    "location_version": { "type": "string" },
    "region": { "type": "string", "enum": ["BRAZIL", "NORTH_SEA_NORWAY", "MIXED"] },

    "records": {
      "type": "object",
      "required": ["record_count", "key_fields"],
      "properties": {
        "record_count": { "type": "integer", "minimum": 0 },
        "key_fields": {
          "type": "array",
          "items": { "type": "string" },
          "minItems": 1
        }
      },
      "additionalProperties": false
    },

    "schema": {
      "type": "object",
      "required": ["format", "fields"],
      "properties": {
        "format": { "type": "string", "enum": ["PARQUET", "CSV", "JSON"] },
        "fields": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "type", "required"],
            "properties": {
              "name": { "type": "string" },
              "type": { "type": "string" },
              "required": { "type": "boolean" },
              "description": { "type": "string" }
            },
            "additionalProperties": false
          }
        }
      },
      "additionalProperties": false
    },

    "storage": {
      "type": "object",
      "required": ["s3_bucket", "s3_prefix", "data_files", "checksums_file", "manifest_path"],
      "properties": {
        "s3_bucket": { "type": "string" },
        "s3_prefix": { "type": "string" },
        "data_files": { "type": "array", "items": { "type": "string" } },
        "checksums_file": { "type": "string" },
        "manifest_path": { "type": "string" }
      },
      "additionalProperties": false
    },

    "provenance": {
      "type": "object",
      "required": ["created_at_utc", "created_by", "source_inputs", "approval"],
      "properties": {
        "created_at_utc": { "type": "string", "format": "date-time" },
        "created_by": { "type": "string" },

        "source_inputs": {
          "type": "array",
          "description": "What the location dataset was derived from (survey, drawings, GIS layers).",
          "items": {
            "type": "object",
            "required": ["source_type", "reference", "ingested_at_utc"],
            "properties": {
              "source_type": {
                "type": "string",
                "enum": ["SURVEY", "ENGINEERING_DRAWING", "GIS_LAYER", "MANUAL_ENTRY", "OTHER"]
              },
              "reference": { "type": "string" },
              "ingested_at_utc": { "type": "string", "format": "date-time" }
            },
            "additionalProperties": false
          }
        },

        "approval": {
          "type": "object",
          "required": ["approved_by", "approved_at_utc", "approval_ref"],
          "properties": {
            "approved_by": { "type": "string" },
            "approved_at_utc": { "type": "string", "format": "date-time" },
            "approval_ref": { "type": "string", "description": "Ticket/doc reference." }
          },
          "additionalProperties": false
        }
      },
      "additionalProperties": false
    },

    "quality": {
      "type": "object",
      "required": ["validation_checks", "flags"],
      "properties": {
        "validation_checks": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["check", "status"],
            "properties": {
              "check": { "type": "string" },
              "status": { "type": "string", "enum": ["PASS", "FAIL", "WARN"] },
              "details": { "type": "string" }
            },
            "additionalProperties": false
          }
        },
        "flags": {
          "type": "array",
          "items": {
            "type": "string",
            "enum": ["APPROVED", "DRAFT", "TIME_VARYING_LOCATIONS_PRESENT", "UNCERTAINTY_HIGH"]
          }
        },
        "notes": { "type": "string" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

---

## 4) `location_manifest.json` — Example

```json
{
  "manifest_version": "v1.0",
  "location_dataset_id": "locset_flexpipes_v1",
  "location_version": "v2025-12-15",
  "region": "NORTH_SEA_NORWAY",
  "records": {
    "record_count": 128,
    "key_fields": ["asset_id", "riser_id"]
  },
  "schema": {
    "format": "PARQUET",
    "fields": [
      { "name": "asset_id", "type": "string", "required": true, "description": "Asset/FPSO identifier" },
      { "name": "riser_id", "type": "string", "required": true, "description": "Riser identifier" },
      { "name": "flexible_pipe_id", "type": "string", "required": false, "description": "Pipe identifier if available" },
      { "name": "location_type", "type": "string", "required": true, "description": "STATIC_POINT or TIME_VARYING" },
      { "name": "lat", "type": "double", "required": true, "description": "WGS84 latitude" },
      { "name": "lon", "type": "double", "required": true, "description": "WGS84 longitude" },
      { "name": "valid_from_utc", "type": "timestamp", "required": true, "description": "Validity window start" },
      { "name": "valid_to_utc", "type": "timestamp", "required": false, "description": "Validity window end" },
      { "name": "uncertainty_radius_m", "type": "double", "required": false, "description": "Estimated uncertainty in meters" },
      { "name": "source", "type": "string", "required": true, "description": "Origin of location" }
    ]
  },
  "storage": {
    "s3_bucket": "flexpipe-data-prod",
    "s3_prefix": "reference/assets/region=NORTH_SEA_NORWAY/location_version=v2025-12-15/",
    "data_files": [
      "locations.parquet"
    ],
    "checksums_file": "checksums/sha256sums.txt",
    "manifest_path": "manifest/location_manifest.json"
  },
  "provenance": {
    "created_at_utc": "2025-12-15T18:02:44Z",
    "created_by": "svc-location-prep",
    "source_inputs": [
      {
        "source_type": "GIS_LAYER",
        "reference": "gis://northsea_assets_layer@2025-12-10",
        "ingested_at_utc": "2025-12-10T09:11:00Z"
      },
      {
        "source_type": "ENGINEERING_DRAWING",
        "reference": "docref://RiserLayoutRevC-FPSO123",
        "ingested_at_utc": "2025-12-12T14:50:00Z"
      }
    ],
    "approval": {
      "approved_by": "eng_integrity_lead",
      "approved_at_utc": "2025-12-15T17:55:00Z",
      "approval_ref": "JIRA-INT-4482"
    }
  },
  "quality": {
    "validation_checks": [
      { "check": "keys_unique(asset_id,riser_id,valid_from_utc)", "status": "PASS" },
      { "check": "lat_lon_within_region_bounds", "status": "PASS" },
      { "check": "no_overlapping_validity_windows", "status": "WARN", "details": "2 risers have overlapping windows due to relocation event; marked TIME_VARYING." }
    ],
    "flags": ["APPROVED", "TIME_VARYING_LOCATIONS_PRESENT"],
    "notes": "Approved dataset for North Sea extraction; TIME_VARYING locations exist for a small subset due to FPSO relocation."
  }
}
```

---

If you want next, I can provide a **third schema** that ties these together cleanly for SMEs/HPC:

* `data_package_manifest.json` (asset + time range → exact curated dataset versions and S3 paths), which becomes the canonical input to OrcaFlex runs.
