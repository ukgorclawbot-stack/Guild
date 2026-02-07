"""
Plugin Template Generator

Generates standardized plugin templates that are compatible with the unified system.
Prevents fragmentation by providing consistent patterns and structures.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from loguru import logger

from core.unified_plugin_system import PluginManifest, PluginType


class PluginTemplateGenerator:
    """Generates standardized plugin templates."""

    def __init__(self, plugins_directory: Optional[Path] = None):
        self.plugins_directory = plugins_directory or Path("plugins")
        self.templates_directory = Path("templates/plugins")
        self.templates_directory.mkdir(parents=True, exist_ok=True)

    def generate_plugin_template(
        self,
        name: str,
        plugin_type: PluginType,
        capabilities: List[str],
        description: str = "",
        git_repository: Optional[str] = None,
        dependencies: List[str] = None,
        hive: str = "aas",
        visibility: str = "global",
        exports: Optional[List[str]] = None,
        kernel: Optional[str] = None,
    ) -> Path:
        """Generate a complete plugin template."""

        dependencies = dependencies or []
        exports = exports or []

        # Create plugin directory
        plugin_dir = self.plugins_directory / name
        plugin_dir.mkdir(parents=True, exist_ok=True)

        # Create manifest
        manifest = PluginManifest(
            name=name,
            version="1.0.0",
            description=description or f"{name} plugin",
            plugin_type=plugin_type,
            capabilities=capabilities,
            dependencies=dependencies,
            git_repository=git_repository,
            intelligence_enabled=True,
            mesh_integration=True,
            hive=hive,
            visibility=visibility,
            exports=exports,
            kernel=kernel,
        )

        # Save manifest
        self._save_manifest(plugin_dir, manifest)

        # Generate plugin code
        self._generate_plugin_code(plugin_dir, manifest)

        # Generate configuration files
        self._generate_config_files(plugin_dir, manifest)

        # Generate documentation
        self._generate_documentation(plugin_dir, manifest)

        logger.success(f"✅ Generated plugin template: {name}")
        return plugin_dir

    def _save_manifest(self, plugin_dir: Path, manifest: PluginManifest):
        """Save the plugin manifest."""
        manifest_data = {
            "name": manifest.name,
            "version": manifest.version,
            "description": manifest.description,
            "plugin_type": manifest.plugin_type.value,
            "capabilities": manifest.capabilities,
            "dependencies": manifest.dependencies,
            "git_repository": manifest.git_repository,
            "author": manifest.author,
            "entry_point": manifest.entry_point,
            "config_schema": manifest.config_schema,
            "intelligence_enabled": manifest.intelligence_enabled,
            "mesh_integration": manifest.mesh_integration,
        }
        hive_payload = {}
        if manifest.hive:
            hive_payload["hive"] = manifest.hive
        if manifest.visibility:
            hive_payload["visibility"] = manifest.visibility
        if manifest.exports:
            hive_payload["exports"] = manifest.exports
        if manifest.kernel:
            hive_payload["kernel"] = manifest.kernel
        if hive_payload:
            manifest_data["extensions"] = {"aas": hive_payload}

        with open(plugin_dir / "manifest.json", "w") as f:
            json.dump(manifest_data, f, indent=2)

    def _generate_plugin_code(self, plugin_dir: Path, manifest: PluginManifest):
        """Generate the main plugin code."""

        # Generate capability methods
        capability_methods = []
        use_integration_stub = manifest.plugin_type == PluginType.INTEGRATION
        for cap in manifest.capabilities:
            method_name = cap.lower().replace(" ", "_").replace("-", "_")
            if use_integration_stub:
                capability_methods.append("""
    async def {method_name}(self, data: Any, context: Dict[str, Any]) -> Any:
        \"\"\"Handle {cap} capability.\"\"\"
        logger.info(f"🔧 Executing {cap} capability")
        return await self._call_endpoint("{cap}", data, context)""")
            else:
                capability_methods.append("""
    async def {method_name}(self, data: Any, context: Dict[str, Any]) -> Any:
        \"\"\"Handle {cap} capability.\"\"\"
        logger.info(f"🔧 Executing {cap} capability")

        # TEMPLATE_TODO: Implement {cap} logic here
        result = {{
            "capability": "{cap}",
            "input_data": data,
            "processed": True,
            "timestamp": datetime.now().isoformat()
        }}

        return result""")

        capability_mapping = []
        for cap in manifest.capabilities:
            method_name = cap.lower().replace(" ", "_").replace("-", "_")
            capability_mapping.append(f'            "{cap}": self.{method_name},')

        extra_imports = ""
        integration_helpers = ""
        if manifest.plugin_type == PluginType.INTEGRATION:
            extra_imports = (
                "import os\\n"
                "import urllib.request\\n"
                "import urllib.error\\n"
                "import urllib.parse\\n"
            )
            integration_helpers = """
    def _get_setting(self, key: str, default: Any = None) -> Any:
        settings = self.config.get("settings") or {}
        return settings.get(key, default)

    def _resolve_api_token(self) -> Optional[str]:
        api_key_env = self._get_setting("api_key_env")
        if api_key_env:
            return os.getenv(api_key_env)
        return None

    def _build_url(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        path_params: Optional[Dict[str, Any]] = None,
    ) -> str:
        base_url = (self._get_setting("base_url") or "").rstrip("/")
        if not base_url:
            raise ValueError("base_url is not configured")
        suffix = path if path.startswith("/") else f"/{path}"
        if path_params:
            try:
                suffix = suffix.format(**path_params)
            except KeyError as exc:
                raise ValueError(f"Missing path param: {exc}") from exc
        url = f"{base_url}{suffix}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        return url

    def _execute_request(self, request: urllib.request.Request, timeout_s: int) -> Dict[str, Any]:
        try:
            with urllib.request.urlopen(request, timeout=timeout_s) as response:
                payload = response.read().decode("utf-8")
                status = response.status
                headers = dict(response.headers.items())
        except urllib.error.HTTPError as exc:
            payload = exc.read().decode("utf-8")
            status = exc.code
            headers = dict(exc.headers.items()) if exc.headers else {}
        except urllib.error.URLError as exc:
            return {"ok": False, "status": None, "error": str(exc), "data": None}

        data = payload
        content_type = headers.get("Content-Type", "")
        if "json" in content_type.lower():
            try:
                data = json.loads(payload or "{}")
            except json.JSONDecodeError:
                data = payload
        return {"ok": 200 <= status < 300, "status": status, "data": data, "raw": payload}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        path_params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        timeout_s = int(self._get_setting("timeout_s", 30))
        url = self._build_url(path, params=params, path_params=path_params)
        request_headers = {"Accept": "application/json"}
        if json_body is not None:
            request_headers["Content-Type"] = "application/json"
        token = self._resolve_api_token()
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        if headers:
            request_headers.update(headers)

        data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        request = urllib.request.Request(url, data=data, headers=request_headers, method=method.upper())
        return await asyncio.to_thread(self._execute_request, request, timeout_s)

    async def _call_endpoint(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        endpoint_map = self._get_setting("endpoint_map", {})
        endpoint = endpoint_map.get(capability_name)
        if not endpoint:
            return {
                "ok": False,
                "status": None,
                "error": f"Endpoint not configured for {capability_name}",
            }
        params = endpoint.get("params")
        if endpoint.get("params_from_data") and isinstance(data, dict):
            params = {**(params or {}), **data}
        path_params = None
        if endpoint.get("path_params_from_data") and isinstance(data, dict):
            path_params = data
        json_body = {"data": data, "context": context}
        if endpoint.get("body_from_data") and isinstance(data, dict):
            json_body = data
        return await self._request(
            endpoint.get("method", "POST"),
            endpoint.get("path", ""),
            params=params,
            path_params=path_params,
            json_body=json_body,
        )
"""

        plugin_code = f'''"""
{manifest.name} Plugin

{manifest.description}

Generated by AAS Unified Plugin System
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from loguru import logger

{extra_imports}from core.unified_plugin_system import UnifiedPluginBase, PluginManifest


class Plugin(UnifiedPluginBase):
    """
    {manifest.name} plugin implementation.

    Capabilities: {", ".join(manifest.capabilities)}
    """

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)

        # Plugin-specific initialization
        self.config = {{}}
        self.state = {{}}

        logger.info(f"🔌 {manifest.name} plugin created")

    async def _plugin_initialize(self) -> None:
        """Initialize plugin-specific resources."""
        logger.info(f"🚀 Initializing {{self.name}} plugin")

        # TEMPLATE_TODO: Add initialization logic here
        # Example: Connect to external services, load configuration, etc.

        # Load configuration if available
        await self._load_configuration()

        logger.success(f"✅ {{self.name}} plugin initialized")

    async def _plugin_start(self) -> None:
        """Start plugin-specific services."""
        logger.info(f"▶️ Starting {{self.name}} plugin")

        # TEMPLATE_TODO: Add startup logic here
        # Example: Start background tasks, open connections, etc.

        logger.success(f"🚀 {{self.name}} plugin started")

    async def _plugin_stop(self) -> None:
        """Stop plugin-specific services."""
        logger.info(f"⏹️ Stopping {{self.name}} plugin")

        # TEMPLATE_TODO: Add cleanup logic here
        # Example: Close connections, stop background tasks, etc.

        logger.success(f"✅ {{self.name}} plugin stopped")

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None
    ) -> Any:
        """Execute a specific capability."""

        # Map capability names to methods
        capability_handlers = {{
{chr(10).join(capability_mapping)}
        }}

        handler = capability_handlers.get(capability_name)
        if not handler:
            raise ValueError(f"Unknown capability: {{capability_name}}")

        # Execute the capability
        return await handler(data, context)

    # Capability implementations
{chr(10).join(capability_methods)}

    # Helper methods
{integration_helpers}

    async def _load_configuration(self):
        """Load plugin configuration."""
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            with open(config_path, 'r') as f:
                self.config = json.load(f)
            logger.info(f"📋 Loaded configuration for {{self.name}}")

    def get_plugin_info(self) -> Dict[str, Any]:
        """Get plugin information."""
        return {{
            "name": self.name,
            "version": self.manifest.version,
            "type": self.manifest.plugin_type.value,
            "capabilities": self.manifest.capabilities,
            "status": self.status.value,
            "config": self.config,
            "state": self.state
        }}


# Plugin factory function (optional, for backward compatibility)
def create_plugin(hub=None) -> Plugin:
    """Create plugin instance."""
    # This would normally load the manifest, but for templates we create it inline
    from core.unified_plugin_system import PluginManifest, PluginType

    manifest = PluginManifest(
        name="{manifest.name}",
        version="{manifest.version}",
        description="{manifest.description}",
        plugin_type=PluginType.{manifest.plugin_type.name},
        capabilities={manifest.capabilities},
        dependencies={manifest.dependencies},
        git_repository={f'"{manifest.git_repository}"' if manifest.git_repository else 'None'},
        intelligence_enabled={str(manifest.intelligence_enabled).lower()},
        mesh_integration={str(manifest.mesh_integration).lower()}
    )

    return Plugin(manifest, hub)
'''

        with open(plugin_dir / "plugin.py", "w") as f:
            f.write(plugin_code)

    def _generate_config_files(self, plugin_dir: Path, manifest: PluginManifest):
        """Generate configuration files."""

        # Generate default config
        default_config = {"enabled": True, "log_level": "INFO", "settings": {}}

        with open(plugin_dir / "config.json", "w") as f:
            json.dump(default_config, f, indent=2)

        # Generate requirements.txt if dependencies exist
        if manifest.dependencies:
            with open(plugin_dir / "requirements.txt", "w") as f:
                for dep in manifest.dependencies:
                    f.write(f"{dep}\n")

    def _generate_documentation(self, plugin_dir: Path, manifest: PluginManifest):
        """Generate plugin documentation."""

        readme_content = """# {manifest.name} Plugin

{manifest.description}

## Overview

This plugin provides the following capabilities:
{chr(10).join(f"- {cap}" for cap in manifest.capabilities)}

## Configuration

The plugin can be configured through `config.json`:

```json
{{
  "enabled": true,
  "log_level": "INFO",
  "settings": {{
    // Add plugin-specific settings here
  }}
}}
```

## Usage

This plugin is automatically loaded by the AAS Unified Plugin System. It integrates with:

- **Intelligence Mesh**: Automatic capability discovery and collaboration
- **Git Integration**: {'Enabled' if manifest.git_repository else 'Disabled'}
- **Performance Monitoring**: Built-in metrics and health checks

## Capabilities

{chr(10).join(f"### {cap}{chr(10)}{chr(10)}TEMPLATE_TODO: Document {cap} capability{chr(10)}" for cap in manifest.capabilities)}

## Development

To modify this plugin:

1. Edit `plugin.py` for core functionality
2. Update `manifest.json` for metadata changes
3. Modify `config.json` for default settings
4. Update this README for documentation

## Generated by AAS Unified Plugin System

This plugin was generated using the AAS Plugin Template Generator.
It follows the unified plugin architecture for maximum compatibility and intelligence integration.
"""

        with open(plugin_dir / "README.md", "w") as f:
            f.write(readme_content)


class PluginMigrationTool:
    """Tool for migrating existing plugins to the unified system."""

    def __init__(self, plugins_directory: Optional[Path] = None):
        self.plugins_directory = plugins_directory or Path("plugins")
        self.backup_directory = Path("backups/plugins")
        self.backup_directory.mkdir(parents=True, exist_ok=True)

    def migrate_plugin(self, plugin_name: str) -> bool:
        """Migrate an existing plugin to the unified system."""
        plugin_dir = self.plugins_directory / plugin_name

        if not plugin_dir.exists():
            logger.error(f"Plugin directory not found: {plugin_dir}")
            return False

        try:
            # Backup original plugin
            self._backup_plugin(plugin_name)

            # Analyze existing plugin
            analysis = self._analyze_existing_plugin(plugin_dir)

            # Generate new unified structure
            self._generate_unified_structure(plugin_dir, analysis)

            logger.success(f"✅ Migrated plugin: {plugin_name}")
            return True

        except Exception as e:
            logger.error(f"❌ Migration failed for {plugin_name}: {e}")
            return False

    def _backup_plugin(self, plugin_name: str):
        """Create backup of existing plugin."""
        import shutil
        from datetime import datetime

        plugin_dir = self.plugins_directory / plugin_name
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_directory / f"{plugin_name}_{timestamp}"

        shutil.copytree(plugin_dir, backup_path)
        logger.info(f"📦 Backed up {plugin_name} to {backup_path}")

    def _analyze_existing_plugin(self, plugin_dir: Path) -> Dict[str, Any]:
        """Analyze existing plugin structure."""
        analysis = {
            "name": plugin_dir.name,
            "has_manifest": False,
            "has_plugin_py": False,
            "capabilities": [],
            "plugin_type": PluginType.UTILITY,
            "description": "",
            "dependencies": [],
        }

        # Check for existing files
        if (plugin_dir / "manifest.json").exists():
            analysis["has_manifest"] = True

        if (plugin_dir / "plugin.py").exists():
            analysis["has_plugin_py"] = True
            # Analyze plugin.py for capabilities
            analysis.update(self._analyze_plugin_code(plugin_dir / "plugin.py"))

        # Check for requirements.txt
        requirements_path = plugin_dir / "requirements.txt"
        if requirements_path.exists():
            with open(requirements_path, "r") as f:
                analysis["dependencies"] = [line.strip() for line in f if line.strip()]

        return analysis

    def _analyze_plugin_code(self, plugin_file: Path) -> Dict[str, Any]:
        """Analyze plugin code to extract capabilities."""
        analysis = {
            "capabilities": [],
            "plugin_type": PluginType.UTILITY,
            "description": "",
        }

        try:
            with open(plugin_file, "r") as f:
                content = f.read()

            # Extract docstring as description
            if '"""' in content:
                start = content.find('"""') + 3
                end = content.find('"""', start)
                if end > start:
                    analysis["description"] = content[start:end].strip()

            # Infer plugin type from content
            if "automation" in content.lower() or "game" in content.lower():
                analysis["plugin_type"] = PluginType.AUTOMATION
            elif "intelligence" in content.lower() or "ai" in content.lower():
                analysis["plugin_type"] = PluginType.INTELLIGENCE
            elif "integration" in content.lower() or "bridge" in content.lower():
                analysis["plugin_type"] = PluginType.INTEGRATION

            # Extract capabilities from method names
            import re

            methods = re.findall(r"def (\w+)", content)

            # Filter out common methods and infer capabilities
            excluded_methods = {"__init__", "setup", "shutdown", "get_info", "register"}
            capabilities = []

            for method in methods:
                if method not in excluded_methods and not method.startswith("_"):
                    # Convert method name to capability name
                    capability = method.replace("_", " ").title()
                    capabilities.append(capability)

            analysis["capabilities"] = capabilities[:5]  # Limit to 5 capabilities

        except Exception as e:
            logger.warning(f"Failed to analyze plugin code: {e}")

        return analysis

    def _generate_unified_structure(self, plugin_dir: Path, analysis: Dict[str, Any]):
        """Generate unified plugin structure."""

        # Generate manifest if it doesn't exist
        if not analysis["has_manifest"]:
            manifest = PluginManifest(
                name=analysis["name"],
                version="1.0.0",
                description=analysis["description"] or f"{analysis['name']} plugin",
                plugin_type=analysis["plugin_type"],
                capabilities=analysis["capabilities"] or ["General"],
                dependencies=analysis["dependencies"],
                intelligence_enabled=True,
                mesh_integration=True,
            )

            # Save manifest
            manifest_data = {
                "name": manifest.name,
                "version": manifest.version,
                "description": manifest.description,
                "plugin_type": manifest.plugin_type.value,
                "capabilities": manifest.capabilities,
                "dependencies": manifest.dependencies,
                "intelligence_enabled": manifest.intelligence_enabled,
                "mesh_integration": manifest.mesh_integration,
            }
            hive_payload = {}
            if manifest.hive:
                hive_payload["hive"] = manifest.hive
            if manifest.visibility:
                hive_payload["visibility"] = manifest.visibility
            if manifest.exports:
                hive_payload["exports"] = manifest.exports
            if manifest.kernel:
                hive_payload["kernel"] = manifest.kernel
            if hive_payload:
                manifest_data["extensions"] = {"aas": hive_payload}

            with open(plugin_dir / "manifest.json", "w") as f:
                json.dump(manifest_data, f, indent=2)

        # Generate migration guide
        migration_guide = """# Migration Guide for {analysis['name']}

This plugin has been migrated to the AAS Unified Plugin System.

## Changes Made

- Added `manifest.json` with plugin metadata
- Plugin now inherits from `UnifiedPluginBase`
- Automatic intelligence mesh integration enabled
- Performance monitoring and metrics added

## Next Steps

1. Review the generated `manifest.json` and update as needed
2. Modify `plugin.py` to inherit from `UnifiedPluginBase`
3. Implement the required abstract methods
4. Test the plugin with the unified system

## Backup

A backup of the original plugin was created in the backups directory.
"""

        with open(plugin_dir / "MIGRATION_GUIDE.md", "w") as f:
            f.write(migration_guide)
