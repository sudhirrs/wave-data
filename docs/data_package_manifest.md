Great — here’s a **concrete `data_package_manifest.json` schema + example**. This is the “contract” that ties together:

* **Location dataset version**
* **Wave dataset package(s)**
* **MRU + process dataset versions**
* The **exact time window** and **purpose** (fatigue run / investigation / model training)

It’s designed so an SME or an OrcaFlex job can fetch one manifest and have everything needed, reproducibly.

---

# `data_package_manifest.json` — Schema (JSON Schema Draft 2020-12)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/data_package_manifest.schema.json",
  "title": "Data Package Manifest",
  "type": "object",
  "required": [
    "manifest_version",
    "package_id",
    "package_type",
    "asset_scope",
    "time_window",
    "location_ref",
    "datasets",
    "storage",
    "provenance",
    "quality"
  ],
  "properties": {
    "manifest_version": { "type": "string", "pattern": "^v\\d+\\.\\d+$" },

    "package_id": {
      "type": "string",
      "description": "Stable, immutable ID for this package instance."
    },

    "package_type": {
      "type": "string",
      "enum": [
        "fatigue.orcaflex_input",
        "fatigue.screening",
        "incident.investigation",
        "model.training",
        "model.inference"
      ]
    },

    "asset_scope": {
      "type": "object",
      "required": ["asset_id"],
      "properties": {
        "asset_id": { "type": "string" },
        "riser_id": { "type": "string" },
        "flexible_pipe_id": { "type": "string" },
        "site_id": { "type": "string" }
      },
      "additionalProperties": false
    },

    "time_window": {
      "type": "object",
      "required": ["start_time_utc", "end_time_utc", "time_zone"],
      "properties": {
        "start_time_utc": { "type": "string", "format": "date-time" },
        "end_time_utc": { "type": "string", "format": "date-time" },
        "time_zone": { "type": "string", "const": "UTC" }
      },
      "additionalProperties": false
    },

    "location_ref": {
      "type": "object",
      "description": "Location dataset/version used for spatial interpretation and metocean extraction reference.",
      "required": ["location_dataset_id", "location_version", "record_id"],
      "properties": {
        "location_dataset_id": { "type": "string" },
        "location_version": { "type": "string" },
        "record_id": { "type": "string" },
        "lat": { "type": "number", "minimum": -90, "maximum": 90 },
        "lon": { "type": "number", "minimum": -180, "maximum": 180 },
        "uncertainty_radius_m": { "type": "number", "minimum": 0 }
      },
      "additionalProperties": false
    },

    "datasets": {
      "type": "array",
      "minItems": 1,
      "description": "Resolved dataset packages (wave, MRU, process, etc.) that fulfill this package.",
      "items": {
        "type": "object",
        "required": ["role", "dataset_type", "dataset_id", "manifest_s3"],
        "properties": {
          "role": {
            "type": "string",
            "description": "How this dataset is used in the package.",
            "enum": [
              "metocean.wave.primary",
              "metocean.wave.fallback",
              "sensor.mru.primary",
              "sensor.process.pressure",
              "sensor.process.temperature",
              "sensor.process.gas",
              "auxiliary.reference"
            ]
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

          "dataset_id": { "type": "string" },

          "manifest_s3": {
            "type": "object",
            "required": ["bucket", "key"],
            "properties": {
              "bucket": { "type": "string" },
              "key": { "type": "string" }
            },
            "additionalProperties": false
          },

          "coverage_alignment": {
            "type": "object",
            "description": "How this dataset aligns with the package time window.",
            "properties": {
              "start_time_utc": { "type": "string", "format": "date-time" },
              "end_time_utc": { "type": "string", "format": "date-time" },
              "alignment_note": { "type": "string" }
            },
            "additionalProperties": false
          },

          "selection": {
            "type": "object",
            "description": "Selection metadata (policy, reason, priority).",
            "properties": {
              "policy_id": { "type": "string" },
              "priority": { "type": "integer", "minimum": 1 },
              "reason": { "type": "string" }
            },
            "additionalProperties": false
          }
        },
        "additionalProperties": false
      }
    },

    "storage": {
      "type": "object",
      "required": ["package_s3"],
      "properties": {
        "package_s3": {
          "type": "object",
          "required": ["bucket", "prefix", "manifest_key", "checksums_key"],
          "properties": {
            "bucket": { "type": "string" },
            "prefix": { "type": "string" },
            "manifest_key": { "type": "string" },
            "checksums_key": { "type": "string" }
          },
          "additionalProperties": false
        },

        "delivery": {
          "type": "object",
          "description": "Optional pointers for SME/HPC consumption convenience.",
          "properties": {
            "pre_signed_urls_supported": { "type": "boolean" },
            "recommended_fetch_method": { "type": "string", "enum": ["S3_DIRECT", "PRESIGNED_URLS", "SYNC_TOOL"] }
          },
          "additionalProperties": false
        }
      },
      "additionalProperties": false
    },

    "provenance": {
      "type": "object",
      "required": ["created_at_utc", "created_by", "resolver_job", "idempotency_key"],
      "properties": {
        "created_at_utc": { "type": "string", "format": "date-time" },
        "created_by": { "type": "string" },

        "resolver_job": {
          "type": "object",
          "required": ["job_name", "job_version", "run_id"],
          "properties": {
            "job_name": { "type": "string" },
            "job_version": { "type": "string" },
            "run_id": { "type": "string" },
            "code_artifact": { "type": "string" }
          },
          "additionalProperties": false
        },

        "idempotency_key": { "type": "string" },

        "requested_by": {
          "type": "object",
          "properties": {
            "user": { "type": "string" },
            "request_ref": { "type": "string", "description": "Ticket/run request reference" }
          },
          "additionalProperties": false
        },

        "notes": { "type": "string" }
      },
      "additionalProperties": false
    },

    "quality": {
      "type": "object",
      "required": ["package_readiness", "warnings"],
      "properties": {
        "package_readiness": {
          "type": "string",
          "enum": ["READY", "READY_WITH_GAPS", "NOT_READY"]
        },
        "warnings": {
          "type": "array",
          "items": { "type": "string" }
        },
        "summary": { "type": "string" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

---

# `data_package_manifest.json` — Example (Fatigue run input)

```json
{
  "manifest_version": "v1.0",
  "package_id": "pkg_FPSO123_R07_2025Q1_orcaflexinput_v2026-01-06",
  "package_type": "fatigue.orcaflex_input",
  "asset_scope": {
    "asset_id": "FPSO123",
    "riser_id": "R07",
    "flexible_pipe_id": "FP-7781",
    "site_id": "FPSO123_SITE"
  },
  "time_window": {
    "start_time_utc": "2025-01-01T00:00:00Z",
    "end_time_utc": "2025-03-31T23:00:00Z",
    "time_zone": "UTC"
  },
  "location_ref": {
    "location_dataset_id": "locset_flexpipes_v1",
    "location_version": "v2025-12-15",
    "record_id": "FPSO123_R07",
    "lat": 57.10,
    "lon": 2.20,
    "uncertainty_radius_m": 250
  },
  "datasets": [
    {
      "role": "metocean.wave.primary",
      "dataset_type": "metocean.wave",
      "dataset_id": "ds_wave_FPSO123_R07_20250101_20250331_cmems_nws_v2026-01-05",
      "manifest_s3": {
        "bucket": "flexpipe-data-prod",
        "key": "raw/source=metocean/provider=copernicus/dataset_id=NWS_WAVE_REANALYSIS/dataset_version=v2025.12/asset_id=FPSO123/riser_id=R07/coverage_start=2025-01-01/coverage_end=2025-03-31/manifest/dataset_manifest.json"
      },
      "coverage_alignment": {
        "start_time_utc": "2025-01-01T00:00:00Z",
        "end_time_utc": "2025-03-31T23:00:00Z",
        "alignment_note": "Full coverage with 2 short gaps recorded in dataset quality."
      },
      "selection": {
        "policy_id": "NORTHSEA_DEFAULT_V1",
        "priority": 1,
        "reason": "Preferred shelf reanalysis for North Sea fatigue."
      }
    },
    {
      "role": "sensor.mru.primary",
      "dataset_type": "sensor.mru",
      "dataset_id": "ds_mru_FPSO123_R07_20250101_20250331_curated_v2026-01-04",
      "manifest_s3": {
        "bucket": "flexpipe-data-prod",
        "key": "curated/signal=mru/asset_id=FPSO123/riser_id=R07/sensor_id=MRU-22/curation_version=v2026-01-04/_metadata/curated_manifest.json"
      },
      "coverage_alignment": {
        "start_time_utc": "2025-01-01T00:00:00Z",
        "end_time_utc": "2025-03-31T23:00:00Z",
        "alignment_note": "Curated MRU aligned to PT1S samples; exported as downsampled PT1S+stats for OrcaFlex input."
      },
      "selection": {
        "policy_id": "MRU_DEFAULT_V1",
        "priority": 1,
        "reason": "Curated best-known MRU stream with QA flags."
      }
    },
    {
      "role": "sensor.process.pressure",
      "dataset_type": "sensor.process",
      "dataset_id": "ds_proc_pressure_FPSO123_R07_20250101_20250331_curated_v2026-01-03",
      "manifest_s3": {
        "bucket": "flexpipe-data-prod",
        "key": "curated/signal=process/metric=pressure/asset_id=FPSO123/riser_id=R07/sensor_id=PT-11/curation_version=v2026-01-03/_metadata/curated_manifest.json"
      },
      "coverage_alignment": {
        "start_time_utc": "2025-01-01T00:00:00Z",
        "end_time_utc": "2025-03-31T23:00:00Z",
        "alignment_note": "Pressure sampled PT10S; gaps < PT5M flagged."
      },
      "selection": {
        "policy_id": "PROCESS_DEFAULT_V1",
        "priority": 1,
        "reason": "Curated pressure stream (offline uploads merged with MQTT)."
      }
    },
    {
      "role": "sensor.process.temperature",
      "dataset_type": "sensor.process",
      "dataset_id": "ds_proc_temp_FPSO123_R07_20250101_20250331_curated_v2026-01-03",
      "manifest_s3": {
        "bucket": "flexpipe-data-prod",
        "key": "curated/signal=process/metric=temperature/asset_id=FPSO123/riser_id=R07/sensor_id=TT-08/curation_version=v2026-01-03/_metadata/curated_manifest.json"
      },
      "coverage_alignment": {
        "start_time_utc": "2025-01-01T00:00:00Z",
        "end_time_utc": "2025-03-31T23:00:00Z",
        "alignment_note": "Temperature sampled PT1M."
      },
      "selection": {
        "policy_id": "PROCESS_DEFAULT_V1",
        "priority": 1,
        "reason": "Curated temperature stream."
      }
    }
  ],
  "storage": {
    "package_s3": {
      "bucket": "flexpipe-data-prod",
      "prefix": "products/fatigue/asset_id=FPSO123/riser_id=R07/data_packages/pkg_FPSO123_R07_2025Q1_orcaflexinput_v2026-01-06/",
      "manifest_key": "data_package_manifest.json",
      "checksums_key": "checksums/sha256sums.txt"
    },
    "delivery": {
      "pre_signed_urls_supported": true,
      "recommended_fetch_method": "PRESIGNED_URLS"
    }
  },
  "provenance": {
    "created_at_utc": "2026-01-06T01:12:33Z",
    "created_by": "svc-data-package-resolver",
    "resolver_job": {
      "job_name": "resolve_data_package",
      "job_version": "0.9.0",
      "run_id": "resolver-7a1d0c12",
      "code_artifact": "gitsha:9c2a1b4"
    },
    "idempotency_key": "FPSO123|R07|fatigue.orcaflex_input|2025-01-01|2025-03-31|loc:v2025-12-15|policy:NORTHSEA_DEFAULT_V1",
    "requested_by": {
      "user": "fatigue_sme_1",
      "request_ref": "JIRA-FAT-1022"
    },
    "notes": "Prepared for OrcaFlex Q1 2025 fatigue run; metocean shelf reanalysis selected per policy."
  },
  "quality": {
    "package_readiness": "READY_WITH_GAPS",
    "warnings": [
      "Wave dataset has 2 gaps (max 3h).",
      "Pressure stream includes offline upload merge; see curated QA summary."
    ],
    "summary": "Usable for fatigue; gap handling required in downstream workflow."
  }
}
```

---

## How this fits your system (why it’s useful)

* **SMEs/HPC only need one file** to fetch everything.
* Every downstream result can cite **package_id** (and therefore exact inputs).
* Handles **mixed modes** (MQTT + offline uploads + separate metocean ingestion) cleanly.

If you want, next I can add:

* a simple **DynamoDB “package index”** schema (package_id → pointers, status, owner),
* and a **resolution algorithm** (“choose best curated version + best metocean package covering the window”).
