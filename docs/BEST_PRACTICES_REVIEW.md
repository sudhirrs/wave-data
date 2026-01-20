# Best Practices Review: Directory Naming & Path Safety

## Executive Summary

Your **partition-style directory naming with `=` signs** is a **strong architectural choice** that aligns with modern data engineering practices. However, there are **critical safety gaps** around identifier validation that need addressing to prevent filesystem and S3 issues.

**Verdict**: Keep the `key=value` pattern, but add input validation and sanitization.

---

## Current Directory Naming Pattern

### ✅ What You're Doing Right

```
data/raw/source=metocean/
  provider=copernicus_global/
    asset_id=FPSO-BR-MERO-001/
      riser_id=RISER-PROD-01/
        coverage_start=2022-01-01/
          coverage_end=2022-03-31/
```

**Advantages:**
1. **Hive/Spark Compatible** - This is the standard Hive partitioning scheme used by Apache Spark, AWS Athena, Delta Lake
2. **Self-Documenting** - Directory names explain their purpose (`asset_id=FPSO-BR-001` vs just `FPSO-BR-001`)
3. **Query-Friendly** - Tools can parse `key=value` to build SQL predicates automatically
4. **Glob-Friendly** - Easy to find: `glob("asset_id=*")` vs parsing unknown structures
5. **Migration-Safe** - Clear mapping when moving between local/S3/data lakes
6. **Provenance-Preserving** - File path alone tells you metadata without opening files

**Industry Precedent:**
- **AWS Athena** expects this format for partitioned tables
- **Apache Hive/Spark** uses this as default partition naming
- **Delta Lake** and **Apache Iceberg** support this pattern
- **Databricks** recommends this for lakehouse architectures

---

## ⚠️ Critical Issues Found

### 1. **No Input Validation on Identifiers**

**Problem**: Your code accepts ANY string for `asset_id` and `riser_id`:

```python
# models.py - CURRENT (UNSAFE)
class AssetLocation(BaseModel):
    asset_id: str = Field(description="FPSO/installation identifier")
    riser_id: str = Field(description="Flexible pipe/riser identifier")
```

**Attack Vectors:**
```bash
# Directory traversal
asset_id="../../../etc/passwd"
# Creates: data/reference/assets/asset_id=../../../etc/passwd/

# Shell injection potential
asset_id="FPSO-BR-001; rm -rf /"
# Creates: data/.../asset_id=FPSO-BR-001; rm -rf //

# Windows reserved names
asset_id="CON"  # Can break Windows filesystems

# S3 issues
asset_id="FPSO//BR//001"  # Double slashes confuse S3 clients
```

### 2. **Characters That Can Break Things**

**Problematic Characters in Filenames/S3 Keys:**

| Character | Problem | Example Impact |
|-----------|---------|----------------|
| `/` | Path separator | `asset_id=FPSO/BR` → Creates subdirectory |
| `\` | Windows path separator | Breaks path logic |
| `..` | Parent directory | `asset_id=..` → Directory traversal |
| `*`, `?` | Glob wildcards | Breaks pattern matching |
| `#` | URL fragment | S3 URLs fail |
| `%` | URL encoding | `%20` interpreted as space |
| `:` | Drive separator (Windows) | `C:` breaks Windows paths |
| `<`, `>`, `"`, `|` | Shell special chars | Command injection risk |
| ` ` (space) | Requires quoting | Breaks many tools |
| Control chars | Terminal issues | `\n`, `\r`, `\x00` |

### 3. **No Sanitization Before Path Construction**

```python
# location.py - CURRENT (UNSAFE)
asset_dir = self.locations_dir / f"asset_id={location.asset_id}"
# Directly uses user input without sanitization!
```

---

## 🔧 Recommended Fixes

### Fix 1: Add Strict Identifier Validation

Add regex validators to your Pydantic models:

```python
# wave_data_acquisition/models.py

import re
from pydantic import field_validator

class AssetLocation(BaseModel):
    """Asset and riser location information."""

    asset_id: str = Field(
        description="FPSO/installation identifier",
        pattern=r"^[A-Z0-9][A-Z0-9_\-]{2,63}$"  # Added pattern validation
    )
    riser_id: str = Field(
        description="Flexible pipe/riser identifier", 
        pattern=r"^[A-Z0-9][A-Z0-9_\-]{2,63}$"  # Added pattern validation
    )
    
    @field_validator("asset_id", "riser_id")
    @classmethod
    def validate_identifier(cls, v: str, info) -> str:
        """
        Validate identifiers are filesystem and S3 safe.
        
        Rules:
        - 3-64 characters
        - Start with alphanumeric
        - Only alphanumerics, hyphens, underscores
        - No consecutive special chars
        - No reserved names
        """
        field_name = info.field_name
        
        # Length check
        if not 3 <= len(v) <= 64:
            raise ValueError(f"{field_name} must be 3-64 characters, got {len(v)}")
        
        # Pattern check (alphanumeric, hyphen, underscore only)
        if not re.match(r"^[A-Z0-9][A-Z0-9_\-]*[A-Z0-9]$", v):
            raise ValueError(
                f"{field_name} must start/end with alphanumeric, "
                f"contain only A-Z, 0-9, hyphens, underscores"
            )
        
        # No consecutive special chars
        if "--" in v or "__" in v or "-_" in v or "_-" in v:
            raise ValueError(f"{field_name} cannot have consecutive special characters")
        
        # No reserved filesystem names
        reserved = {"CON", "PRN", "AUX", "NUL", "COM1", "LPT1"}
        if v.upper() in reserved:
            raise ValueError(f"{field_name} cannot use reserved name: {v}")
        
        return v
```

**Valid Examples:**
- ✅ `FPSO-BR-MERO-001`
- ✅ `RISER-PROD-01`
- ✅ `PLATFORM-NO-001`

**Rejected Examples:**
- ❌ `FPSO/BR/001` (contains `/`)
- ❌ `../etc/passwd` (path traversal)
- ❌ `FPSO BR 001` (contains spaces)
- ❌ `CON` (Windows reserved)
- ❌ `F` (too short)

### Fix 2: Add Utility Function for Safe Path Construction

Create a defensive path builder:

```python
# wave_data_acquisition/utils.py

from pathlib import Path
from typing import Optional
import re

def build_safe_partition_path(
    base_dir: Path,
    partitions: dict[str, str],
    validate: bool = True
) -> Path:
    """
    Build partition-style directory path safely.
    
    Args:
        base_dir: Base directory
        partitions: Dict of partition keys and values
        validate: Whether to validate partition values
        
    Returns:
        Safe Path object
        
    Raises:
        ValueError: If partition values contain unsafe characters
        
    Example:
        >>> build_safe_partition_path(
        ...     Path("data/raw"),
        ...     {"source": "metocean", "asset_id": "FPSO-BR-001"}
        ... )
        Path("data/raw/source=metocean/asset_id=FPSO-BR-001")
    """
    path = base_dir
    
    for key, value in partitions.items():
        if validate:
            # Validate partition value
            if not isinstance(value, str) or not value:
                raise ValueError(f"Partition {key} must be non-empty string")
            
            # Check for path separators
            if "/" in value or "\\" in value:
                raise ValueError(
                    f"Partition {key}='{value}' contains path separator"
                )
            
            # Check for parent directory references
            if ".." in value:
                raise ValueError(
                    f"Partition {key}='{value}' contains parent directory reference"
                )
            
            # Check for control characters
            if any(ord(c) < 32 for c in value):
                raise ValueError(
                    f"Partition {key}='{value}' contains control characters"
                )
        
        # Build path component
        path = path / f"{key}={value}"
    
    # Ensure result is within base_dir (prevent traversal)
    try:
        path.resolve().relative_to(base_dir.resolve())
    except ValueError:
        raise ValueError(
            f"Resulting path {path} escapes base directory {base_dir}"
        )
    
    return path
```

### Fix 3: Update Path Construction Code

Update `location.py` and `retriever.py`:

```python
# wave_data_acquisition/location.py

from wave_data_acquisition.utils import build_safe_partition_path

def register_location(self, location: AssetLocation) -> Path:
    """Register a new asset location."""
    # OLD (UNSAFE):
    # asset_dir = self.locations_dir / f"asset_id={location.asset_id}"
    # riser_dir = asset_dir / "risers" / f"riser_id={location.riser_id}"
    
    # NEW (SAFE):
    asset_dir = build_safe_partition_path(
        self.locations_dir,
        {"asset_id": location.asset_id}
    )
    riser_dir = build_safe_partition_path(
        asset_dir / "risers",
        {"riser_id": location.riser_id}
    )
    version_dir = build_safe_partition_path(
        riser_dir,
        {"location_version": location.location_version}
    )
    # ... rest of code
```

```python
# wave_data_acquisition/retriever.py

def _get_output_directory(
    self,
    request: WaveDataRequest,
    provider: str,
    start_time: datetime,
    end_time: datetime,
) -> Path:
    """Generate output directory path."""
    # OLD (UNSAFE):
    # return (
    #     self.data_dir / "raw" / "source=metocean"
    #     / f"provider={provider}"
    #     / f"asset_id={request.asset_id}"
    #     ...
    # )
    
    # NEW (SAFE):
    return build_safe_partition_path(
        self.data_dir / "raw",
        {
            "source": "metocean",
            "provider": provider,
            "asset_id": request.asset_id,
            "riser_id": request.riser_id,
            "coverage_start": start_time.strftime('%Y-%m-%d'),
            "coverage_end": end_time.strftime('%Y-%m-%d'),
        }
    )
```

### Fix 4: Add S3 Key Validation

S3 has additional restrictions:

```python
# wave_data_acquisition/storage.py

def _validate_s3_key(self, key: str) -> None:
    """
    Validate S3 object key.
    
    S3 Safe Character Set:
    - Alphanumerics: a-z, A-Z, 0-9
    - Special chars: ! - _ . * ' ( )
    - Path separator: /
    
    Avoid: & $ @ = ; : + , ?
    """
    # Check total length (S3 limit: 1024 bytes UTF-8)
    if len(key.encode('utf-8')) > 1024:
        raise ValueError(f"S3 key exceeds 1024 bytes: {key}")
    
    # Check for problematic characters
    problematic = set("&$@=;:+,? ")
    if any(c in problematic for c in key):
        raise ValueError(
            f"S3 key contains problematic characters: {key}\n"
            f"Avoid: {problematic}"
        )
    
    # Check for consecutive slashes
    if "//" in key:
        raise ValueError(f"S3 key contains consecutive slashes: {key}")
    
    # Check for leading/trailing slashes
    if key.startswith("/") or key.endswith("/"):
        raise ValueError(f"S3 key has leading/trailing slash: {key}")
```

---

## 📋 Implementation Checklist

- [ ] Add `pattern` validation to `asset_id` and `riser_id` in `models.py`
- [ ] Add `validate_identifier` field validator to `AssetLocation`
- [ ] Add `validate_identifier` field validator to `WaveDataRequest`
- [ ] Create `build_safe_partition_path()` in `utils.py`
- [ ] Update `location.py` to use safe path builder
- [ ] Update `retriever.py` to use safe path builder
- [ ] Add `_validate_s3_key()` to `storage.py`
- [ ] Add tests for identifier validation (valid/invalid cases)
- [ ] Add tests for path traversal attempts
- [ ] Update documentation with identifier naming rules
- [ ] Add CLI validation error messages
- [ ] Audit existing data directories for non-compliant names

---

## 🎯 Naming Policy Documentation

Add to your project documentation:

### Asset/Riser Identifier Naming Rules

**Format**: `[A-Z0-9][A-Z0-9_-]*[A-Z0-9]`

**Rules:**
1. Length: 3-64 characters
2. Start and end with alphanumeric (A-Z, 0-9)
3. Middle: alphanumerics, hyphens (`-`), underscores (`_`)
4. No consecutive special characters (`--`, `__`, `-_`)
5. No reserved names (CON, PRN, AUX, NUL, COM1, LPT1)
6. Case-insensitive but UPPERCASE preferred for consistency

**Examples:**
```bash
✅ FPSO-BR-MERO-001       # Good: hyphen-separated
✅ RISER-PROD-01          # Good: descriptive
✅ PLATFORM-NO-001        # Good: clear prefix
✅ SUBSEA_TEMPLATE_A      # Good: underscore-separated
✅ WHP1234                # Good: alphanumeric

❌ FPSO BR 001            # Bad: contains spaces
❌ RISER/PROD/01          # Bad: contains slashes
❌ ../PLATFORM-001        # Bad: path traversal
❌ FPSO--BR--001          # Bad: consecutive hyphens
❌ -RISER-001             # Bad: starts with hyphen
❌ R1                     # Bad: too short
❌ CON                    # Bad: reserved name
```

---

## 🔍 Testing Recommendations

Add these test cases:

```python
# tests/test_validation.py

import pytest
from wave_data_acquisition.models import AssetLocation

def test_valid_asset_ids():
    """Valid asset IDs should be accepted."""
    valid_ids = [
        "FPSO-BR-MERO-001",
        "RISER-PROD-01", 
        "PLATFORM-NO-001",
        "SUBSEA_TEMPLATE_A",
        "WHP1234",
    ]
    for asset_id in valid_ids:
        loc = AssetLocation(
            asset_id=asset_id,
            riser_id="RISER-A",
            # ... other required fields
        )
        assert loc.asset_id == asset_id

def test_invalid_asset_ids():
    """Invalid asset IDs should be rejected."""
    invalid_cases = [
        ("FPSO BR 001", "space"),
        ("RISER/PROD/01", "slash"),
        ("../etc/passwd", "path traversal"),
        ("FPSO--BR", "consecutive hyphens"),
        ("-RISER-001", "starts with hyphen"),
        ("R1", "too short"),
        ("CON", "reserved name"),
        ("FPSO\nBR", "control char"),
    ]
    for invalid_id, reason in invalid_cases:
        with pytest.raises(ValueError, match=reason):
            AssetLocation(
                asset_id=invalid_id,
                riser_id="RISER-A",
                # ...
            )

def test_path_traversal_prevention():
    """Path traversal attempts should be blocked."""
    from wave_data_acquisition.utils import build_safe_partition_path
    from pathlib import Path
    
    with pytest.raises(ValueError, match="escapes base"):
        build_safe_partition_path(
            Path("/data"),
            {"asset_id": "../../../etc"}
        )
```

---

## 🚀 Migration Strategy (If You Have Existing Data)

If you already have directories with problematic names:

```bash
# 1. Audit existing directories
find data -type d -name "*=*" | while read dir; do
    basename "$dir" | grep -E '[^A-Za-z0-9_=-]' && echo "PROBLEM: $dir"
done

# 2. Create migration script
python scripts/migrate_unsafe_names.py --dry-run
# Review changes, then:
python scripts/migrate_unsafe_names.py --execute

# 3. Update manifests to reflect new paths
python scripts/update_manifests_after_migration.py
```

---

## 📚 Additional Recommendations

### 1. Add Version Field to Manifests

Track schema version for forward compatibility:

```python
class DatasetManifest(BaseModel):
    manifest_version: str = "v1.0"  # Add this
    # ... existing fields
```

### 2. Consider URL Encoding for Display

When showing paths in UIs or logs, URL-encode special characters:

```python
from urllib.parse import quote

def display_path(partition_dict: dict) -> str:
    """Format partition dict for display."""
    return "/".join(f"{k}={quote(v)}" for k, v in partition_dict.items())
```

### 3. Document in .github/copilot-instructions.md

Add section on identifier rules so AI assistants enforce them.

---

## 🎓 Summary

**Keep your `key=value` directory structure** - it's excellent for data engineering.

**Add validation immediately** - Prevent security and operational issues:
1. ✅ Regex pattern validation in Pydantic models
2. ✅ Safe path construction utility
3. ✅ S3 key validation
4. ✅ Comprehensive testing

**Your current naming is readable AND correct** - just needs safety guardrails.

The `=` character is **completely safe** in filenames on all modern systems (Linux, macOS, Windows, S3). The danger is in the *values* (the identifiers), not the structure.

---

## Questions?

- **Q: Can we use lowercase in asset IDs?**  
  A: Yes, but UPPERCASE is preferred for consistency. Update regex to `[A-Za-z0-9]` if needed.

- **Q: What about international characters (é, ñ, 中)?**  
  A: Avoid for portability. If required, use ASCII transliteration (é→e).

- **Q: Should we validate `coverage_start` dates?**  
  A: Yes! Dates are formatted by code (`strftime`) so already safe, but add format validation.

- **Q: What about provider names?**  
  A: Use enum (already done with `Provider` enum) - prevents invalid values.
