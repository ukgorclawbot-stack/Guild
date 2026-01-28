#!/usr/bin/env python3
"""
Test suite for AAS-268: Plugin Versioning System
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'plugins'))

from versioning import Version, VersionConstraint, PluginVersionManager


def test_version_parsing():
    """Test semantic version parsing"""
    print("\n📝 Testing Version Parsing...")
    
    v1 = Version.parse("1.2.3")
    assert v1.major == 1
    assert v1.minor == 2
    assert v1.patch == 3
    print("  ✓ Basic version parsing works")
    
    v2 = Version.parse("2.0.0-beta")
    assert v2.prerelease == "beta"
    print("  ✓ Prerelease version parsing works")
    
    # Test string representation
    assert str(v1) == "1.2.3"
    assert str(v2) == "2.0.0-beta"
    print("  ✓ Version string representation works")


def test_version_comparison():
    """Test version comparison operators"""
    print("\n📝 Testing Version Comparison...")
    
    v1 = Version(1, 0, 0)
    v2 = Version(1, 1, 0)
    v3 = Version(2, 0, 0)
    
    assert v1 < v2
    assert v2 < v3
    assert v1 <= v2
    assert v2 == Version(1, 1, 0)
    print("  ✓ Version comparison operators work")


def test_version_constraints():
    """Test version constraint matching"""
    print("\n📝 Testing Version Constraints...")
    
    v = Version(1, 2, 5)
    
    # Test exact match
    constraint_eq = VersionConstraint("==1.2.5")
    assert constraint_eq.satisfies(v)
    print("  ✓ Exact version constraint works")
    
    # Test >= constraint
    constraint_gte = VersionConstraint(">=1.2.0")
    assert constraint_gte.satisfies(v)
    print("  ✓ Greater-than-or-equal constraint works")
    
    # Test tilde constraint (compatible patch versions)
    constraint_tilde = VersionConstraint("~1.2.0")
    assert constraint_tilde.satisfies(Version(1, 2, 5))
    assert not constraint_tilde.satisfies(Version(1, 3, 0))
    print("  ✓ Tilde (~) constraint works")
    
    # Test caret constraint (compatible minor versions)
    constraint_caret = VersionConstraint("^1.0.0")
    assert constraint_caret.satisfies(Version(1, 5, 3))
    assert not constraint_caret.satisfies(Version(2, 0, 0))
    print("  ✓ Caret (^) constraint works")


def test_plugin_version_manager():
    """Test plugin version registry"""
    print("\n📝 Testing Plugin Version Manager...")
    
    manager = PluginVersionManager()
    
    # Register versions
    manager.register_version("my_plugin", Version(1, 2, 3))
    assert manager.registry["my_plugin"] == Version(1, 2, 3)
    print("  ✓ Version registration works")
    
    # Check compatibility
    constraint = VersionConstraint(">=1.0.0")
    assert manager.check_compatibility("my_plugin", constraint)
    print("  ✓ Compatibility checking works")
    
    # Get latest compatible version
    versions = [Version(1, 0, 0), Version(1, 5, 0), Version(2, 0, 0)]
    latest = manager.get_latest_compatible("my_plugin", versions)
    assert latest == Version(1, 5, 0)
    print("  ✓ Latest compatible version selection works")


def main():
    print("=" * 60)
    print("🧪 AAS-268: Plugin Versioning System Tests")
    print("=" * 60)
    
    try:
        test_version_parsing()
        test_version_comparison()
        test_version_constraints()
        test_plugin_version_manager()
        
        print("\n" + "=" * 60)
        print("[OK] ALL VERSIONING TESTS PASSED!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
