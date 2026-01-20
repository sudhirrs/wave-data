#!/usr/bin/env python3
"""
Migration script to identify and optionally rename directories with unsafe names.

This script:
1. Scans existing data directories for unsafe naming patterns
2. Reports issues found
3. Optionally renames directories to safe names (with --execute flag)
4. Updates manifests to reflect new paths
"""

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Add parent directory to path to import project modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from wave_data_acquisition.utils import validate_identifier


def sanitize_identifier(identifier: str) -> str:
    """
    Convert an unsafe identifier to a safe one.
    
    Args:
        identifier: Potentially unsafe identifier
        
    Returns:
        Safe identifier following naming rules
    """
    # Remove or replace problematic characters
    safe = identifier.upper()
    
    # Replace slashes and backslashes with hyphens
    safe = safe.replace("/", "-").replace("\\", "-")
    
    # Replace spaces with hyphens
    safe = safe.replace(" ", "-")
    
    # Remove other problematic characters
    safe = re.sub(r"[^A-Z0-9_\-]", "", safe)
    
    # Replace consecutive special chars with single hyphen
    safe = re.sub(r"[-_]{2,}", "-", safe)
    
    # Ensure starts and ends with alphanumeric
    safe = safe.strip("-_")
    
    # Ensure minimum length
    if len(safe) < 3:
        safe = f"ASSET-{safe}"
    
    # Ensure maximum length
    if len(safe) > 64:
        safe = safe[:64]
    
    # Final cleanup
    safe = safe.rstrip("-_")
    
    return safe


def check_identifier(identifier: str, field_name: str) -> tuple[bool, Optional[str]]:
    """
    Check if identifier is safe.
    
    Args:
        identifier: Identifier to check
        field_name: Name of the field (for error messages)
        
    Returns:
        (is_safe, error_message) tuple
    """
    try:
        validate_identifier(identifier, field_name)
        return (True, None)
    except ValueError as e:
        return (False, str(e))


def scan_partition_directories(base_dir: Path, partition_prefix: str) -> list[dict]:
    """
    Scan directories with partition-style naming.
    
    Args:
        base_dir: Base directory to scan
        partition_prefix: Partition key prefix (e.g., 'asset_id=')
        
    Returns:
        List of directory info dicts
    """
    issues = []
    pattern = f"{partition_prefix}*"
    
    for dir_path in base_dir.glob(pattern):
        if not dir_path.is_dir():
            continue
        
        # Extract identifier from directory name
        dir_name = dir_path.name
        if "=" not in dir_name:
            continue
        
        _, identifier = dir_name.split("=", 1)
        
        # Check if identifier is safe
        is_safe, error = check_identifier(identifier, partition_prefix.rstrip("="))
        
        if not is_safe:
            safe_identifier = sanitize_identifier(identifier)
            issues.append({
                "path": str(dir_path),
                "partition_key": partition_prefix.rstrip("="),
                "current_name": identifier,
                "error": error,
                "suggested_name": safe_identifier,
                "new_path": str(dir_path.parent / f"{partition_prefix}{safe_identifier}"),
            })
    
    return issues


def scan_all_directories(data_dir: Path) -> dict[str, list]:
    """
    Scan all data directories for unsafe names.
    
    Args:
        data_dir: Root data directory
        
    Returns:
        Dictionary of issues by category
    """
    all_issues = {
        "assets": [],
        "risers": [],
        "raw_assets": [],
        "raw_risers": [],
    }
    
    # Scan location registry
    locations_dir = data_dir / "reference" / "assets"
    if locations_dir.exists():
        # Scan asset_id directories
        all_issues["assets"] = scan_partition_directories(locations_dir, "asset_id=")
        
        # Scan riser_id directories (nested)
        for asset_dir in locations_dir.glob("asset_id=*"):
            risers_dir = asset_dir / "risers"
            if risers_dir.exists():
                all_issues["risers"].extend(
                    scan_partition_directories(risers_dir, "riser_id=")
                )
    
    # Scan raw data directories
    raw_dir = data_dir / "raw" / "source=metocean"
    if raw_dir.exists():
        for provider_dir in raw_dir.glob("provider=*"):
            # Scan asset_id directories
            all_issues["raw_assets"].extend(
                scan_partition_directories(provider_dir, "asset_id=")
            )
            
            # Scan riser_id directories (nested)
            for asset_dir in provider_dir.glob("asset_id=*"):
                all_issues["raw_risers"].extend(
                    scan_partition_directories(asset_dir, "riser_id=")
                )
    
    return all_issues


def rename_directory(old_path: Path, new_path: Path, dry_run: bool = True) -> bool:
    """
    Rename a directory safely.
    
    Args:
        old_path: Current directory path
        new_path: New directory path
        dry_run: If True, don't actually rename
        
    Returns:
        True if renamed (or would be renamed), False if skipped
    """
    if not old_path.exists():
        print(f"  ⚠ Source does not exist: {old_path}")
        return False
    
    if new_path.exists():
        print(f"  ⚠ Target already exists: {new_path}")
        return False
    
    if dry_run:
        print(f"  [DRY RUN] Would rename:")
        print(f"    FROM: {old_path}")
        print(f"    TO:   {new_path}")
        return True
    else:
        try:
            shutil.move(str(old_path), str(new_path))
            print(f"  ✓ Renamed:")
            print(f"    FROM: {old_path}")
            print(f"    TO:   {new_path}")
            return True
        except Exception as e:
            print(f"  ✗ Failed to rename: {e}")
            return False


def update_manifests_in_directory(directory: Path, old_name: str, new_name: str, dry_run: bool = True):
    """
    Update manifests to reflect renamed directories.
    
    Args:
        directory: Directory containing manifests
        old_name: Old identifier name
        new_name: New identifier name
        dry_run: If True, don't actually update files
    """
    manifest_files = list(directory.rglob("*manifest*.json"))
    
    for manifest_file in manifest_files:
        try:
            with open(manifest_file, "r") as f:
                data = json.load(f)
            
            # Check if manifest contains the old name
            manifest_str = json.dumps(data)
            if old_name in manifest_str:
                if dry_run:
                    print(f"    [DRY RUN] Would update manifest: {manifest_file}")
                else:
                    # Replace old name with new name
                    manifest_str = manifest_str.replace(old_name, new_name)
                    data = json.loads(manifest_str)
                    
                    with open(manifest_file, "w") as f:
                        json.dump(data, f, indent=2)
                    print(f"    ✓ Updated manifest: {manifest_file}")
        except Exception as e:
            print(f"    ✗ Failed to update manifest {manifest_file}: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Migrate directories with unsafe names to safe names"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Root data directory (default: data)",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually perform migrations (default is dry-run)",
    )
    parser.add_argument(
        "--update-manifests",
        action="store_true",
        help="Update manifests after renaming (only with --execute)",
    )
    
    args = parser.parse_args()
    
    if not args.data_dir.exists():
        print(f"❌ Data directory not found: {args.data_dir}")
        return 1
    
    print("=" * 80)
    print("🔍 Scanning for unsafe directory names...")
    print("=" * 80)
    print()
    
    all_issues = scan_all_directories(args.data_dir)
    
    total_issues = sum(len(issues) for issues in all_issues.values())
    
    if total_issues == 0:
        print("✅ No issues found! All directory names are safe.")
        return 0
    
    print(f"⚠️  Found {total_issues} directories with unsafe names:\n")
    
    # Report issues by category
    for category, issues in all_issues.items():
        if not issues:
            continue
        
        print(f"\n{category.upper().replace('_', ' ')}:")
        print("-" * 80)
        
        for issue in issues:
            print(f"\n📁 {issue['current_name']}")
            print(f"   Path: {issue['path']}")
            print(f"   Issue: {issue['error']}")
            print(f"   Suggested: {issue['suggested_name']}")
    
    if not args.execute:
        print("\n" + "=" * 80)
        print("🔵 DRY RUN MODE - No changes made")
        print("=" * 80)
        print("\nTo perform migrations, run with --execute flag:")
        print(f"  python {sys.argv[0]} --execute")
        if total_issues > 0:
            print("\nTo also update manifests:")
            print(f"  python {sys.argv[0]} --execute --update-manifests")
        return 0
    
    # Execute migrations
    print("\n" + "=" * 80)
    print("🚀 EXECUTING MIGRATIONS")
    print("=" * 80)
    
    renamed_count = 0
    
    for category, issues in all_issues.items():
        if not issues:
            continue
        
        print(f"\n{category.upper().replace('_', ' ')}:")
        
        for issue in issues:
            old_path = Path(issue["path"])
            new_path = Path(issue["new_path"])
            
            if rename_directory(old_path, new_path, dry_run=False):
                renamed_count += 1
                
                if args.update_manifests:
                    update_manifests_in_directory(
                        new_path,
                        issue["current_name"],
                        issue["suggested_name"],
                        dry_run=False,
                    )
    
    print("\n" + "=" * 80)
    print(f"✅ Migration complete! Renamed {renamed_count} directories.")
    print("=" * 80)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
