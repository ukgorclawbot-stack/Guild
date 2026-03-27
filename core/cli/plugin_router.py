import json
from typing import Optional
from .router_utils import _safe_text

class PluginCLI:
    def __init__(self, hub):
        self.hub = hub

    @staticmethod
    def _parse_json(raw: Optional[str], label: str) -> Optional[dict]:
        if raw is None:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"\n[ERROR] Invalid {label} JSON: {exc}\n")
            return None

    def list_installed(self):
        specs = self.hub.plugin_runtime.list_installed()
        running = self.hub.plugin_runtime.list_running()
        if not specs:
            print("\nNo runtime plugins installed.\n")
            return
        print("\nInstalled runtime plugins:")
        for plugin_id in sorted(specs.keys()):
            spec = specs[plugin_id]
            state = "running" if plugin_id in running else "stopped"
            print(f"  - {plugin_id} v{spec.version} ({state})")
            print(f"    venv: {spec.venv_path}")
            if spec.entry_point:
                print(f"    entry: {spec.entry_point}")
        print("")

    def list_catalog(self):
        entries = self.hub.plugin_runtime.list_catalog()
        if not entries:
            print("\nNo catalog entries found.\n")
            return
        print("\nCatalog plugins:")
        for entry in entries:
            auto_update = "auto" if entry.auto_update else "manual"
            print(f"  - {entry.plugin_id} ({auto_update})")
            print(f"    url: {entry.url}")
            print(f"    ref: {entry.ref}")
            if entry.description:
                print(f"    desc: {entry.description}")
        print("")

    def install_git(self, plugin_id: str, url: str, ref: str):
        record = self.hub.plugin_installer.install_git(plugin_id, url, ref)
        print(f"\n[OK] Installed {record.id} v{record.version}")
        print(f"     Runtime: {record.runtime_path}\n")

    def install_from_catalog(self, plugin_id: str, ref: Optional[str] = None):
        record = self.hub.plugin_runtime.install_from_catalog(plugin_id, ref=ref)
        print(f"\n[OK] Installed {record.id} v{record.version}")
        print(f"     Runtime: {record.runtime_path}\n")

    async def check_updates(self, plugin_id: Optional[str] = None):
        updates = await self.hub.plugin_runtime.check_updates(plugin_id)
        if not updates:
            print("\nNo git-based plugins found.\n")
            return
        available = [u for u in updates if u.get("update_available")]
        print("\nPlugin update status:")
        for entry in updates:
            status = "update" if entry.get("update_available") else "current"
            auto = "auto" if entry.get("auto_update") else "manual"
            print(
                f"  - {entry.get('id')} ({status}, {auto}) "
                f"{entry.get('current_commit')} -> {entry.get('latest_commit')}"
            )
        if available:
            print(f"\nUpdates available: {len(available)}\n")
        else:
            print("\nAll plugins are current.\n")

    async def update_plugins(
        self,
        plugin_id: Optional[str] = None,
        auto_only: bool = False,
        check_only: bool = False,
    ):
        if check_only:
            await self.check_updates(plugin_id)
            return
        results = await self.hub.plugin_runtime.update_plugins(
            plugin_id=plugin_id, respect_auto_update=auto_only
        )
        if not results:
            print("\nNo updates applied.\n")
            return
        print("\nUpdated plugins:")
        for record in results:
            print(f"  - {record.get('id')} v{record.get('version')}")
            print(f"    runtime: {record.get('runtime', {}).get('path')}")
        print("")

    def describe(self, plugin_id: str):
        details = self.hub.plugin_runtime.describe_plugin(plugin_id)
        if details is None:
            print(f"\n[ERROR] Plugin {plugin_id} is not running.\n")
            return
        print(json.dumps(details, indent=2))

    async def start(self, plugin_id: str, detach: bool = False):
        process = await self.hub.plugin_runtime.start_plugin(plugin_id)
        if detach:
            print(f"\n[OK] Started {plugin_id} (PID {process.process.pid})\n")
            return
        print(f"\n[OK] Started {plugin_id}. Press Ctrl+C to stop.\n")
        try:
            await process.process.wait()
        except KeyboardInterrupt:
            await self.hub.plugin_runtime.stop_plugin(plugin_id)

    async def stop(self, plugin_id: str):
        await self.hub.plugin_runtime.stop_plugin(plugin_id)
        print(f"\n[OK] Stopped {plugin_id}\n")

    async def invoke_command(
        self, plugin_id: str, command: str, raw_args: Optional[str]
    ):
        args = self._parse_json(raw_args, "args")
        if args is None:
            return
        result = await self.hub.plugin_runtime.invoke_command(
            plugin_id, command, args=args
        )
        print(json.dumps(result, indent=2))

    async def run_job(self, plugin_id: str, job_id: str, raw_payload: Optional[str]):
        payload = self._parse_json(raw_payload, "payload")
        if payload is None:
            return
        result = await self.hub.plugin_runtime.run_job(
            plugin_id, job_id, payload=payload
        )
        print(json.dumps(result, indent=2))
