#!/usr/bin/env python3
"""
Test suite for AAS-271: Plugin Sandboxing
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'plugins'))

from sandboxing import (Capability, ResourceLimits, SandboxPolicy,
                        PluginSandbox, SandboxManager)


def test_capability_validation():
    """Test capability-based access control"""
    print("\n📝 Testing Capability Validation...")
    
    policy = SandboxPolicy(
        plugin_id="test_plugin",
        allowed_capabilities={Capability.FILE_READ, Capability.NETWORK}
    )
    sandbox = PluginSandbox(policy)
    
    # Test allowed capability
    assert sandbox.validate_capability(Capability.FILE_READ)
    print("  ✓ Allowed capability validated")
    
    # Test denied capability
    assert not sandbox.validate_capability(Capability.SUBPROCESS)
    assert sandbox.has_violations()
    print("  ✓ Denied capability blocked")


def test_file_access_control():
    """Test file system access restrictions"""
    print("\n📝 Testing File Access Control...")
    
    policy = SandboxPolicy(
        plugin_id="test_plugin",
        allowed_capabilities={Capability.FILE_READ},
        allowed_paths={"/safe/path", "/data"}
    )
    sandbox = PluginSandbox(policy)
    
    # Test allowed path
    assert sandbox.validate_file_access("/safe/path/file.txt", "read")
    print("  ✓ Allowed file path validated")
    
    # Test denied path
    assert not sandbox.validate_file_access("/etc/passwd", "read")
    assert sandbox.has_violations()
    print("  ✓ Denied file path blocked")


def test_network_access_control():
    """Test network access restrictions"""
    print("\n📝 Testing Network Access Control...")
    
    policy = SandboxPolicy(
        plugin_id="test_plugin",
        allowed_capabilities={Capability.NETWORK},
        allowed_hosts={"api.example.com", "cdn.example.com"}
    )
    sandbox = PluginSandbox(policy)
    
    # Test allowed host
    assert sandbox.validate_network_access("api.example.com")
    print("  ✓ Allowed host validated")
    
    # Test denied host
    assert not sandbox.validate_network_access("evil.com")
    print("  ✓ Denied host blocked")


def test_module_import_restrictions():
    """Test module import blocking"""
    print("\n📝 Testing Module Import Restrictions...")
    
    policy = SandboxPolicy(
        plugin_id="test_plugin",
        restricted_modules={"os", "subprocess", "sys"}
    )
    sandbox = PluginSandbox(policy)
    
    # Test blocked module
    assert not sandbox.validate_import("os")
    print("  ✓ Restricted module blocked")
    
    # Test allowed module
    assert sandbox.validate_import("json")
    print("  ✓ Allowed module permitted")


def test_resource_limits():
    """Test resource limit enforcement"""
    print("\n📝 Testing Resource Limits...")
    
    limits = ResourceLimits(
        max_memory_mb=256,
        max_cpu_percent=25,
        max_threads=2,
        timeout_seconds=10
    )
    
    policy = SandboxPolicy(
        plugin_id="test_plugin",
        resource_limits=limits
    )
    sandbox = PluginSandbox(policy)
    
    enforced = sandbox.get_enforced_limits()
    assert enforced["max_memory_mb"] == 256
    assert enforced["timeout_seconds"] == 10
    print("  ✓ Resource limits enforced")


def test_sandbox_manager():
    """Test sandbox policy management"""
    print("\n📝 Testing Sandbox Manager...")
    
    manager = SandboxManager()
    
    # Register policy
    policy = SandboxPolicy(
        plugin_id="plugin1",
        allowed_capabilities={Capability.FILE_READ}
    )
    manager.register_policy(policy)
    print("  ✓ Policy registration works")
    
    # Create sandbox
    sandbox = manager.create_sandbox("plugin1")
    assert sandbox is not None
    print("  ✓ Sandbox creation works")
    
    # Enforce sandbox on unknown plugin (creates default restrictive)
    default_sandbox = manager.enforce("unknown_plugin")
    assert default_sandbox is not None
    print("  ✓ Default restrictive sandbox created")


def main():
    print("=" * 60)
    print("🧪 AAS-271: Plugin Sandboxing Tests")
    print("=" * 60)
    
    try:
        test_capability_validation()
        test_file_access_control()
        test_network_access_control()
        test_module_import_restrictions()
        test_resource_limits()
        test_sandbox_manager()
        
        print("\n" + "=" * 60)
        print("[OK] ALL SANDBOXING TESTS PASSED!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
