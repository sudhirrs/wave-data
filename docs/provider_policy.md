Below is a **practical provider policy table** you can put straight into a design/spec document.
It’s written so that **engineering can implement retrieval jobs without hard-coding assumptions**, and you can **swap providers later** without breaking contracts.

I’m intentionally explicit about **resolution, latency, and when to fall back**, because those are the failure modes in fatigue work.

---

# Wave Data Provider Policy Table

**Flexible Pipe Riser Fatigue – Brazil & North Sea**

---

## Policy goals (what this table enforces)

1. **Engineering-first accuracy** (shelf models for North Sea where possible)
2. **Long historical coverage** (from installation date)
3. **Predictable latency** (know when data is “complete enough” to use)
4. **Graceful fallback** (no pipeline break if a product is unavailable)

---

## Region: Brazil Offshore

| Priority                      | Provider          | Dataset / Product (logical ID)                                | Spatial Resolution | Temporal Resolution | Historical Coverage | Latency (typical)            | Usage Policy                                       |
| ----------------------------- | ----------------- | ------------------------------------------------------------- | ------------------ | ------------------- | ------------------- | ---------------------------- | -------------------------------------------------- |
| P1 (Default)                  | Copernicus Marine | **GLOBAL_REANALYSIS_WAVE** (global multiyear wave reanalysis) | ~0.2°–0.25°        | Hourly              | ~1993 → present     | ~1–3 months behind real time | **Primary fatigue hindcast source** for Brazil     |
| P2 (Fallback / Cross-check)   | ERA5 (CDS)        | **ERA5_WAVES**                                                | ~0.5°              | Hourly              | ~1979 → present     | ~2–3 months                  | Use if Copernicus unavailable or for validation    |
| P3 (Operational context only) | NOAA WW3          | **WW3_GLOBAL**                                                | ~0.5°–1.0°         | 1–3 hourly          | Rolling             | Near real time               | **Not primary for fatigue life**; ops context only |

### Brazil policy notes

* Brazil installations are typically **deepwater** → global models are acceptable for long-term fatigue.
* Prefer **reanalysis/hindcast**, not forecasts, for damage accumulation.
* Partitioned swell/wind-sea parameters are **optional**, but should be retrieved if available.

---

## Region: North Sea (Norwegian Sector / NWS Shelf)

| Priority              | Provider          | Dataset / Product (logical ID)                                   | Spatial Resolution | Temporal Resolution | Historical Coverage                 | Latency (typical) | Usage Policy                                    |
| --------------------- | ----------------- | ---------------------------------------------------------------- | ------------------ | ------------------- | ----------------------------------- | ----------------- | ----------------------------------------------- |
| P1 (Preferred)        | Copernicus Marine | **NWS_SHELF_WAVE_REANALYSIS** (North West Shelf wave reanalysis) | ~0.05°–0.1°        | Hourly              | ~1993 → present (product-dependent) | ~1–3 months       | **Primary fatigue source for North Sea**        |
| P2 (Fallback)         | Copernicus Marine | **GLOBAL_REANALYSIS_WAVE**                                       | ~0.2°–0.25°        | Hourly              | ~1993 → present                     | ~1–3 months       | Use if shelf product unavailable for time range |
| P3 (Cross-check)      | ERA5 (CDS)        | **ERA5_WAVES**                                                   | ~0.5°              | Hourly              | ~1979 → present                     | ~2–3 months       | Validation / long backfill                      |
| P4 (Operational only) | NOAA WW3          | **WW3_NORTH_ATLANTIC**                                           | ~0.25°–0.5°        | 1–3 hourly          | Rolling                             | Near real time    | Ops / situational awareness only                |

### North Sea policy notes

* **Shelf resolution matters**: wave transformation, shallow-water effects, and directional spreading are important for riser fatigue.
* Use **global reanalysis only as fallback**, never as first choice if shelf reanalysis exists.
* For installations near coast or complex bathymetry, document limitations in the manifest.

---

## Latency & “data readiness” policy (critical for automation)

| Dataset Type          | Considered “complete” when              | Safe for fatigue runs |
| --------------------- | --------------------------------------- | --------------------- |
| Copernicus reanalysis | Provider marks time window as finalized | Yes                   |
| ERA5 reanalysis       | Monthly dataset finalized               | Yes                   |
| Operational WW3       | Immediately                             | **No** (ops only)     |

**Rule:**
Fatigue calculations **must reference a dataset package whose `coverage_end ≤ (now – latency_buffer)`**.

Latency buffer:

* Copernicus: **60–90 days**
* ERA5: **90 days**

---

## Variable policy (what to request)

### Mandatory (all regions)

* Significant wave height **Hs**
* Wave period: **Tp or Tm** (explicitly record which)
* Mean wave direction (convention documented)

### Strongly recommended

* Wind-sea vs swell partitions (Hs, Tp, Dir per partition)
* Quality flags / provider confidence metrics

### Optional (advanced)

* 2D spectra (only if your OrcaFlex workflow actually consumes it)
* Stokes drift (if coupling to advanced hydrodynamics)

---

## Spatial extraction policy

| Aspect    | Default                        | Allowed override                   |
| --------- | ------------------------------ | ---------------------------------- |
| Method    | Nearest grid point             | Bilinear interpolation (flagged)   |
| Geometry  | Point extraction               | Small bbox (≤0.25°)                |
| Reference | Flexible pipe location dataset | Manual override only with approval |

**Rationale:**
Nearest-neighbor extraction is **traceable and defensible**. Interpolation must be explicitly recorded.

---

## Provider selection logic (pseudo-code)

```text
IF region == "NORTH_SEA":
    IF NWS_SHELF_WAVE_REANALYSIS covers [installation_date, end_date]:
        use NWS_SHELF_WAVE_REANALYSIS
    ELSE:
        use GLOBAL_REANALYSIS_WAVE
ELSE IF region == "BRAZIL":
    use GLOBAL_REANALYSIS_WAVE

IF historical start < provider start:
    backfill missing period using ERA5_WAVES (flag as mixed-source)
```

Every mixed-source dataset must:

* be split into **separate dataset packages**, or
* clearly record source transitions in the manifest.

---

## What must be recorded in every wave dataset manifest

* `region_policy_id` (e.g., `BRAZIL_DEFAULT_V1`)
* `provider` and `product_id`
* `spatial_resolution`, `temporal_resolution`
* `latency_assumption_days`
* `extraction_method`
* `variables_retrieved` (with definitions)
* `known_limitations` (free text, engineer-readable)

---

## Why this policy is evolvable

* You can add:

  * a new Brazil regional model
  * higher-res North Sea products
  * commercial vendors later
    **without changing downstream fatigue tooling**
* Automation keys off **policy IDs**, not hard-coded datasets
* SMEs can always see *why* a dataset was chosen

---


