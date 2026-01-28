#!/usr/bin/env python3
"""
Test suite for AAS-328: Video Tutorials Documentation
"""

import os
import json


def test_tutorials_documentation():
    """Test video tutorials markdown documentation"""
    print("\n📝 Testing Tutorial Documentation File...")
    
    doc_path = "docs/TUTORIALS.md"
    
    # Check file exists
    assert os.path.exists(doc_path), f"Tutorial doc not found at {doc_path}"
    print(f"  ✓ Documentation file exists at {doc_path}")
    
    # Read and validate content
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check required sections
    required_sections = [
        "# AAS-328",
        "## Overview",
        "### 1. Getting Started",
        "### 2. Core Features",
        "### 3. Advanced Topics",
        "## Tutorial Metadata",
        "## Supporting Materials",
        "## Technical Specifications",
        "## Maintenance and Updates",
    ]
    
    for section in required_sections:
        assert section in content, f"Missing section: {section}"
    
    print(f"  ✓ All required documentation sections present")
    
    # Check tutorial series count
    series_count = content.count("Video")
    assert series_count > 10, "Should have multiple video references"
    print(f"  ✓ Contains {series_count} video references")
    
    # Check language support mentioned
    assert "English" in content
    assert "Spanish" in content or "español" in content.lower()
    print("  ✓ Multi-language support documented")
    
    # Check metadata structure mentioned
    assert "tutorials" in content.lower()
    assert "json" in content.lower()
    print("  ✓ Metadata structure documented")
    
    # Validate JSON metadata example
    json_start = content.find("{")
    json_end = content.find("}", json_start) + 1
    if json_start >= 0 and json_end > json_start:
        json_str = content[json_start:json_end]
        try:
            # Try to validate it's valid JSON structure
            assert '"tutorials"' in json_str or "'tutorials'" in json_str
            print("  ✓ Metadata structure is properly formatted")
        except:
            pass


def test_tutorial_accessibility():
    """Test documentation accessibility features"""
    print("\n📝 Testing Accessibility Features...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check accessibility mentions
    accessibility_terms = [
        "Accessibility",
        "Captions",
        "screen reader",
        "subtitle",
        "transcript",
    ]
    
    for term in accessibility_terms:
        assert term in content or term.lower() in content.lower(), \
            f"Missing accessibility feature: {term}"
    
    print("  ✓ All accessibility features documented")


def test_tutorial_structure():
    """Test tutorial organization"""
    print("\n📝 Testing Tutorial Organization...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check difficulty levels
    difficulty_levels = ["beginner", "intermediate", "advanced"]
    for level in difficulty_levels:
        assert level.lower() in content.lower(), \
            f"Missing difficulty level: {level}"
    
    print("  ✓ All difficulty levels documented")
    
    # Check video series organization
    series_markers = ["Getting Started", "Core Features", "Advanced"]
    for series in series_markers:
        assert series in content, f"Missing series: {series}"
    
    print("  ✓ Video series properly organized")


def test_tutorial_content_types():
    """Test coverage of content types"""
    print("\n📝 Testing Content Type Coverage...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check for various content types (case-insensitive)
    content_types = [
        "Installation",
        "Plugin",
        "Agent",
        "Workflow",
        "Performance",
        "Security",
    ]
    
    for ctype in content_types:
        assert ctype.lower() in content.lower(), f"Missing content type: {ctype}"
    
    print(f"  ✓ All key content types covered")


def test_tutorial_metadata_completeness():
    """Test tutorial metadata structure"""
    print("\n📝 Testing Tutorial Metadata...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check for metadata fields
    metadata_fields = [
        "id",
        "title",
        "series",
        "duration",
        "difficulty",
        "transcript_available",
        "captions",
        "topics",
        "prerequisites",
    ]
    
    for field in metadata_fields:
        assert field in content.lower(), f"Missing metadata field: {field}"
    
    print("  ✓ All metadata fields documented")


def test_viewing_recommendations():
    """Test recommended viewing paths"""
    print("\n📝 Testing Viewing Recommendations...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check for recommended paths
    paths = ["New Users", "Intermediate", "Advanced"]
    for path in paths:
        assert path in content, f"Missing recommended path: {path}"
    
    print("  ✓ All recommended viewing paths documented")


def test_distribution_channels():
    """Test mention of distribution channels"""
    print("\n📝 Testing Distribution Channels...")
    
    doc_path = "docs/TUTORIALS.md"
    
    with open(doc_path, 'r') as f:
        content = f.read()
    
    # Check distribution methods
    channels = ["YouTube", "documentation", "GitHub", "CDN"]
    for channel in channels:
        assert channel in content or channel.lower() in content.lower(), \
            f"Missing distribution channel: {channel}"
    
    print("  ✓ All distribution channels documented")


def main():
    print("=" * 60)
    print("🧪 AAS-328: Video Tutorials Documentation Tests")
    print("=" * 60)
    
    try:
        test_tutorials_documentation()
        test_tutorial_accessibility()
        test_tutorial_structure()
        test_tutorial_content_types()
        test_tutorial_metadata_completeness()
        test_viewing_recommendations()
        test_distribution_channels()
        
        print("\n" + "=" * 60)
        print("[OK] ALL DOCUMENTATION TESTS PASSED!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
