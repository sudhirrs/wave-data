# Spatial Accuracy and Data Source Evaluation

## Executive Summary

After reviewing the wave data acquisition implementation against the specification, the current approach is **correct** but needs better documentation about spatial accuracy. This document explains:

1. Why Copernicus Global is the right source for Brazil
2. Expected spatial offsets for different providers
3. Improvements made to track spatial accuracy
4. Recommendations for future enhancements

---

## Current Implementation Assessment

### ✅ What's Working Correctly

1. **Provider Selection**: Copernicus Marine Global product is the correct primary source for Brazil per [provider_policy.md](provider_policy.md)
2. **Spatial Resolution**: 0.2° (~22 km grid spacing) is documented and appropriate for deepwater Brazil
3. **Temporal Resolution**: 3-hourly data meets spec requirements (hourly preferred, 3-hourly acceptable)
4. **Data Quality**: 100% complete records, proper wave parameters (Hs, direction, period, partitions)

### ⚠️ Issues Identified and Fixed

1. **Lat/Lon Coordinate Structure** (FIXED)
   - **Issue**: Coordinates were collapsed to scalars, losing dimensional information
   - **Impact**: Made spatial verification difficult, not CF-compliant
   - **Fix**: Now preserved as 1D dimensions: `(latitude: 1, longitude: 1, time: 713)`
   - **Benefit**: Better traceability, easier to verify in downstream analysis

2. **Spatial Offset Documentation** (FIXED)
   - **Issue**: No record of actual vs requested grid point
   - **Impact**: Users couldn't verify spatial accuracy
   - **Fix**: NetCDF attributes and manifest now include:
     - `requested_latitude`, `requested_longitude` 
     - `actual_latitude`, `actual_longitude`
     - `spatial_offset_km` (calculated distance)
   - **Example**: FPSO Guanabara shows 5.96 km offset (well within 0.2° grid spacing)

---

## Spatial Accuracy by Provider

### Copernicus Marine Global (Current)

**Resolution**: 0.2° × 0.2° (~22 km × 22 km)  
**Expected Offset**: 0-15 km (half grid spacing)  
**Actual for FPSO Guanabara**: 5.96 km ✅

```
Requested:  -24.58366°S, -42.25627°W (FPSO location)
Actual:     -24.60000°S, -42.20001°W (nearest grid point)
Distance:   5.96 km (0.054° diagonal)
```

**Accuracy Assessment**:
- ✅ Excellent for deepwater Brazil (water depth >> grid spacing)
- ✅ Wave climate well-represented at this scale
- ✅ Suitable for fatigue analysis (waves are large-scale phenomena)

### ERA5 (Alternative, Not Yet Implemented)

**Resolution**: 0.5° × 0.5° (~55 km × 55 km)  
**Expected Offset**: 0-40 km  
**Trade-offs**:
- ➖ Coarser resolution (2.5× larger grid)
- ➕ Longer history (1979 vs 1993)
- ➕ Useful for backfill before Copernicus start date
- ➕ Good for cross-validation

**Recommendation**: Implement ERA5 provider for:
1. Historical backfill (pre-1993)
2. Cross-validation studies
3. Redundancy if Copernicus unavailable

### Copernicus NWS Shelf (For North Sea, Not Implemented)

**Resolution**: 0.05-0.1° (~5-11 km)  
**Expected Offset**: 0-5 km  
**Use Case**: Norwegian North Sea installations
**Status**: Planned, not yet implemented

---

## When is Spatial Accuracy Critical?

### Low Sensitivity (Current Use Case) ✅

**Scenario**: Deepwater Brazil FPSO (>1000m depth)
- Wave climate is **regionally consistent**
- Bathymetry effects minimal at asset location
- 5-10 km offset is **negligible** for wave statistics
- **Conclusion**: Copernicus Global 0.2° is appropriate

### Medium Sensitivity

**Scenario**: Shelf/coastal installations (50-200m depth)
- Wave transformation more significant
- Local bathymetry matters
- Higher resolution preferable (0.05-0.1°)
- **Recommendation**: Use NWS Shelf product for North Sea

### High Sensitivity

**Scenario**: Near-shore or complex bathymetry (<50m depth)
- Strong wave transformation
- Local effects dominate
- May need **regional/operational models** or measurements
- **Recommendation**: Document limitations in manifest

---

## Validation Against Specification

### [spec.md](spec.md) Requirements

| Requirement | Status | Notes |
|------------|--------|-------|
| Copernicus Global for Brazil | ✅ Implemented | Primary source |
| ERA5 as alternative | ⚠️ Planned | Not yet implemented |
| Hourly temporal resolution | ⚠️ 3-hourly | Acceptable per spec |
| Point extraction | ✅ Implemented | With nearest-neighbor |
| Spatial coverage metadata | ✅ Fixed | Now includes actual coordinates |
| Quality control | ✅ Implemented | Missing data, gaps, ranges |

### [provider_policy.md](provider_policy.md) Compliance

| Policy | Status | Notes |
|--------|--------|-------|
| Region-based provider selection | ✅ Implemented | BRAZIL_DEFAULT → Copernicus Global |
| Spatial resolution documentation | ✅ Fixed | Now explicit: "0.2deg" |
| Extraction method traceability | ✅ Fixed | Recorded in attributes |
| Fallback strategy | ⚠️ Partial | ERA5 planned but not implemented |
| Variable definitions | ✅ Implemented | VHM0, VMDR, VTM10, partitions |

---

## Improvements Made

### 1. Coordinate Structure (CF-Compliant)

**Before**:
```python
Dimensions: (time: 713)
Coordinates:
  * time       (time) datetime64[ns]
    latitude   float32              # ← Scalar, no dimension
    longitude  float32              # ← Scalar, no dimension
```

**After**:
```python
Dimensions: (latitude: 1, longitude: 1, time: 713)
Coordinates:
  * latitude   (latitude) float32   # ← Proper dimension
  * longitude  (longitude) float32  # ← Proper dimension
  * time       (time) datetime64[ns]
```

**Benefits**:
- CF-conventions compliant
- Easier to work with in xarray/pandas
- Spatial information preserved
- Compatible with multi-point extensions

### 2. NetCDF Metadata Attributes

```python
# New global attributes in wave_data.nc
ds.attrs['requested_latitude'] = -24.58366
ds.attrs['requested_longitude'] = -42.25627
ds.attrs['actual_latitude'] = -24.600000381469727
ds.attrs['actual_longitude'] = -42.20001220703125
ds.attrs['extraction_method'] = 'nearest'
ds.attrs['spatial_offset_km'] = 5.961205432378097
```

### 3. Dataset Manifest Enhancement

```json
{
  "spatial_coverage": {
    "lat": -24.58366,
    "lon": -42.25627,
    "extraction_method": "nearest",
    "grid_resolution": "0.2deg",
    "bounding_box": {
      "requested": {"lat": -24.58366, "lon": -42.25627},
      "actual": {"lat": -24.600000381469727, "lon": -42.20001220703125},
      "offset_km": 5.961205432378097
    }
  }
}
```

---

## Recommendations

### Immediate (High Priority)

1. ✅ **DONE**: Fix coordinate structure to preserve dimensions
2. ✅ **DONE**: Add spatial offset metadata to NetCDF and manifest
3. ⚠️ **TODO**: Update CLI to display spatial offset in summary
4. ⚠️ **TODO**: Add warning if offset > 20 km (indicates potential issue)

### Short-Term (Next Sprint)

1. **Implement ERA5 Provider**
   - Purpose: Alternative source for validation and backfill
   - API: Copernicus Climate Data Store (CDS)
   - Resolution: 0.5° (coarser but longer history)
   - Use cases:
     - Cross-validation against Copernicus Marine
     - Historical backfill before 1993
     - Redundancy if primary source unavailable

2. **Add Bilinear Interpolation Option**
   - Currently: Only nearest-neighbor implemented
   - Benefit: Smoother spatial interpolation
   - Trade-off: Less conservative, but may be preferred for some applications
   - Implementation: Already in code, needs testing

3. **Spatial QC Checks**
   - Warn if offset > grid resolution
   - Flag if bathymetry changes significantly between points
   - Compare with nearby grid points for consistency

### Long-Term (Future Enhancements)

1. **Copernicus NWS Shelf for North Sea**
   - Higher resolution (0.05-0.1°)
   - Better for shelf installations
   - Requires separate provider implementation

2. **Multi-Point Extraction**
   - Extract small bounding box instead of single point
   - Enable spatial sensitivity studies
   - Assess wave climate spatial variability

3. **Measurement Integration**
   - Compare with in-situ buoy data (if available)
   - Validation statistics in manifest
   - Bias correction for local effects

4. **Operational Forecasts**
   - NOAA WaveWatch III for recent/forecast data
   - Update fatigue estimates in near-real-time
   - Separate workflow from hindcast

---

## Spatial Accuracy Guidelines for Users

### When to Trust the Data

✅ **Deepwater installations** (depth > 500m)
- Wave climate is regionally consistent
- Grid point 5-10 km away is representative
- 0.2° resolution is appropriate

✅ **Open ocean locations** (>50 km from coast)
- Minimal bathymetric effects
- Wave field smooth at this scale
- Model skill highest in deep water

### When to Be Cautious

⚠️ **Shelf installations** (50-200m depth)
- Wave transformation may be significant
- Consider higher-resolution product (NWS Shelf)
- Validate with measurements if available

⚠️ **Near-shore locations** (<50m depth or <20 km from coast)
- Strong local effects
- Model resolution may be insufficient
- Document limitations in analysis

⚠️ **Complex bathymetry** (canyons, seamounts, islands)
- Local wave focusing/defocusing
- Model may not resolve features
- Consider measurement campaign

### How to Verify Spatial Accuracy

1. **Check manifest `spatial_coverage.bounding_box`**:
   ```json
   "offset_km": 5.961205432378097  // Should be < grid_resolution/2
   ```

2. **Inspect NetCDF attributes**:
   ```python
   ds = xr.open_dataset("wave_data.nc")
   print(f"Offset: {ds.attrs['spatial_offset_km']:.1f} km")
   ```

3. **Compare nearby grid points** (if using multi-point extraction):
   - Check spatial gradients
   - Assess wave field smoothness
   - Flag if high variability

---

## Conclusion

The current wave data acquisition system is **correctly implemented** for Brazil deepwater installations:

✅ Appropriate provider (Copernicus Global)  
✅ Adequate resolution (0.2° for deepwater)  
✅ Proper spatial metadata (after fixes)  
✅ CF-compliant data structure (after fixes)  
✅ Full traceability (coordinates, offsets, methods)

**Next steps**:
1. Implement ERA5 provider for validation and backfill
2. Add CLI warnings for large spatial offsets
3. Plan NWS Shelf provider for future North Sea work
4. Document spatial accuracy in user-facing reports

---

## References

- [spec.md](spec.md) - Wave data acquisition specification
- [provider_policy.md](provider_policy.md) - Provider selection rules
- [Copernicus Marine Documentation](https://data.marine.copernicus.eu)
- [CF Conventions](http://cfconventions.org/) - NetCDF metadata standards
- [FPSO Guanabara Example](data/raw/source=metocean/provider=copernicus_global/asset_id=FPSO-BR-MERO-001/)
