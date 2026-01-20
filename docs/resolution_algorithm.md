Below is a concrete **resolution algorithm** for building a `data_package_manifest.json` for an `(asset_id, riser_id, time_window, package_type)` request. It is designed for your reality:

* **Mixed ingestion** (MQTT + offline uploads + delayed backfills)
* **Multiple metocean providers** (North Sea shelf preferred; global fallback; ERA5 backfill)
* **Versioned curated datasets** with QA flags
* **Idempotent** and auditable

I’ll give: (1) rules, (2) step-by-step algorithm, (3) gap/backfill strategy, (4) output selection decisions.

---

## 0) Inputs and registries assumed

**Inputs to resolver**

* `asset_id`, `riser_id`, `time_window(start,end)`
* `package_type` (e.g., `fatigue.orcaflex_input`)
* `required_roles` derived from package_type
  Example for fatigue: `metocean.wave.primary`, `sensor.mru.primary`, `sensor.process.pressure`, `sensor.process.temperature` (gas optional)

**Registries**

* **Asset Registry**: installation date, region (BRAZIL / NORTH_SEA), current policy id, etc.
* **Location Registry**: approved `location_version` records with validity windows and lat/lon
* **Dataset Registry**: dataset packages with fields:

  * `dataset_type`, `role capability`, `asset_id/riser_id`, `coverage_start/end`
  * `state` (AVAILABLE / PARTIAL / FAILED / DEPRECATED)
  * `curation_version` (for curated datasets)
  * `quality metrics` (missing_fraction, max_gap, flags)
  * `provider details` (for metocean)
  * pointer to `dataset_manifest.json`

---

## 1) Key rules (so behavior is predictable)

### R1 — Prefer curated over raw for analysis packages

For `fatigue.orcaflex_input`, select **curated** datasets unless explicitly requested otherwise.

### R2 — Use “approved location version” valid for the window

Location is a dependency: you resolve location first and record it in the package.

### R3 — Meteocean provider selection follows region policy

* North Sea: **NWS shelf reanalysis** → fallback global → backfill ERA5 if needed
* Brazil: **Global reanalysis** → backfill ERA5 if needed

### R4 — Package must meet readiness threshold (or be explicitly “READY_WITH_GAPS”)

Define acceptance thresholds per role (example defaults below).

### R5 — Never silently stitch providers without recording it

If metocean needs multiple sources, either:

* include multiple datasets (`metocean.wave.primary`, `metocean.wave.fallback/backfill`) **or**
* create a derived curated metocean “merged” dataset with explicit `MIXED_SOURCE` flag.

### R6 — Idempotency

Resolver should return the same package for the same inputs *unless* a newer “preferred” curated version is published and policy allows auto-upgrade.

---

## 2) Acceptance thresholds (tune with SMEs)

These are reasonable defaults; make them config-driven:

**Wave (metocean.wave.primary)**

* missing_fraction ≤ 0.01 (1%)
* max_gap_duration ≤ PT6H
* time_resolution: PT1H preferred, accept coarser only with warning

**MRU**

* missing_fraction ≤ 0.005 (0.5%) for fatigue windows
* max_gap_duration ≤ PT10M (or whatever your fatigue workflow tolerates)
* sampling: keep native in curated; export-specific downsample happens later

**Process (pressure/temp)**

* missing_fraction ≤ 0.05 (5%) often acceptable depending on use
* max_gap_duration ≤ PT1H

If thresholds fail: package can still be built but marked `READY_WITH_GAPS` or `NOT_READY`.

---

## 3) Resolution algorithm (step-by-step)

### Step A — Resolve region policy and installation constraints

1. Lookup `asset` → get:

   * `region`
   * `installation_date`
   * `region_policy_id`
2. Clamp time window:

   * `window_start = max(request_start, installation_date)` (for fatigue history start)
   * Keep original requested in notes if clamped.

### Step B — Resolve location for the window (and handle time-varying)

3. Query location registry for records where:

   * `asset_id`, `riser_id`
   * `valid_from <= window_end` and (`valid_to` is null or `valid_to >= window_start`)
   * `status=APPROVED`
4. If **exactly one** record covers entire window → use it.
5. If **multiple** records (time-varying location):

   * Choose one of these strategies (policy-driven):

     * **B1: Segment the package** into multiple sub-windows (recommended for correctness)
     * **B2: Choose representative location** (midpoint time) with `TIME_VARYING` warning (only for coarse fatigue screening)
   * For fatigue.orcaflex_input, default to **B1** (segment).
6. Record `location_ref` in package + list all location records used if segmented.

### Step C — Resolve metocean wave datasets

7. Determine candidate provider order from policy:

   * North Sea: `[NWS_SHELF, GLOBAL]` then backfill `ERA5`
   * Brazil: `[GLOBAL]` then backfill `ERA5`
8. For each candidate provider in order:

   * Find datasets in registry with:

     * `dataset_type=metocean.wave`
     * matching `asset_id/riser_id` (or `site_id`)
     * coverage overlapping window
     * `state in {AVAILABLE, PARTIAL}` (prefer AVAILABLE)
     * not deprecated
   * Score candidates (see scoring below) and select best.
9. If selected dataset doesn’t fully cover window:

   * Attempt to fill missing portion by:

     * same provider but different package (adjacent coverage)
     * else next provider (fallback/backfill)
10. Decide stitching strategy:

* If multiple datasets are needed:

  * Either list them separately in `datasets[]` with roles:

    * `metocean.wave.primary` (main)
    * `metocean.wave.fallback` / `metocean.wave.backfill`
  * Or generate a merged curated metocean extraction and reference that as primary (Phase-2).

### Step D — Resolve MRU curated dataset

11. Query curated MRU datasets for `(asset_id,riser_id)` overlapping window.
12. Prefer:

* newest `curation_version` that is **APPROVED/PRODUCTION**
* minimal missing_fraction and max_gap
* “best-known” flag if you maintain one

13. If only partial coverage exists:

* If raw backfill exists (offline upload landed raw but not curated yet):

  * either wait for curation (if async) or mark package `NOT_READY`
  * OR run a quick curation job inline (only if you explicitly allow)

14. If multiple MRU sensors exist:

* Apply sensor priority mapping from Asset Registry (primary/secondary MRU)
* If primary is insufficient, fall back to secondary with warning.

### Step E — Resolve process datasets (pressure/temp/gas)

15. For each required metric:

* Query curated dataset type `sensor.process` with `metric=pressure` etc.
* Same scoring and coverage logic as MRU, but thresholds looser.

16. If a metric is optional (e.g., gas composition):

* allow missing, but record warning.

### Step F — Package-level quality + readiness

17. Compute readiness:

* If any mandatory role fails hard threshold → `NOT_READY`
* Else if any role has gaps beyond preferred threshold → `READY_WITH_GAPS`
* Else `READY`

18. Generate `warnings[]` summarizing:

* missing fractions
* provider fallback/backfill use
* time-varying location segmentation
* latency assumptions (especially for near-real-time end dates)

### Step G — Emit manifest + idempotency

19. Construct `idempotency_key` using stable components:

* `asset_id|riser_id|package_type|start|end|location_version(s)|policy_id|preferred_curated_versions`

20. If a package with same idempotency_key already exists and policy allows reuse → return it.
21. Else write new package manifest to S3 + register in Package Index.

---

## 4) Candidate scoring function (simple, works well)

For each candidate dataset package, compute a score:

```
score =
  + 50 * coverage_fraction(window)          # 0..1
  - 30 * missing_fraction
  - 10 * max_gap_hours_normalized
  + 10 * (is_preferred_provider ? 1 : 0)
  + 10 * (is_curated ? 1 : 0)
  +  5 * (is_latest_version ? 1 : 0)
  - 20 * (flags include SUSPECT_VALUES ? 1 : 0)
  - 50 * (state == PARTIAL ? 1 : 0)         # unless no AVAILABLE exists
```

Tie-breakers:

1. Preferred provider
2. Newer curated version
3. Lower missing_fraction
4. Finer resolution

---

## 5) Handling segmentation (time-varying location or dataset discontinuities)

If location changes within the window, or metocean provider changes, create either:

### Option S1 — Single package with internal segments (recommended)

Manifest gets an extra optional field (you can add later):

* `segments[]` each with its own `time_window` + dataset refs.

This keeps one “job input” for OrcaFlex, but explicitly records segments.

### Option S2 — Multiple packages per segment

Simpler implementation: resolver returns a list of `package_id`s for each segment.

For fatigue.orcaflex_input, S1 is nicer long-term.

---

## 6) Example decision outcomes (what the resolver should do)

**Case: North Sea, shelf dataset covers most of window but has a 2-week gap**

* `metocean.wave.primary` = NWS shelf (main coverage)
* `metocean.wave.fallback/backfill` = global or ERA5 covering the gap
* package readiness likely `READY_WITH_GAPS`
* warnings include “mixed source; gap filled by ERA5 between …”

**Case: MRU arrives via offline upload but curated not built yet**

* If policy says “curation required for fatigue input” → `NOT_READY`
* Or if policy allows “raw OK for screening” → build `fatigue.screening` package with raw MRU manifest

---

## 7) Implementation tip (keep it evolvable)

Make the resolver driven by a config object:

* thresholds per role
* provider priority per region
* “segmentation required?” per package_type
* “auto-upgrade to newest curated version?” yes/no

Then the algorithm stays stable while policies evolve.

---

If you want, I can translate the above into:

* a **YAML policy config** (region policies + thresholds + sensor priorities), and
* a **Step Functions state machine outline** for `ResolveDataPackage` (states + retries + failure modes).
