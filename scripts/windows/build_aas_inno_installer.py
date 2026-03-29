#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ISCC_PATH = Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")


def _windows_path(value: Path) -> str:
    return str(value).replace("/", "\\")


def _inno_escape(value: str) -> str:
    return str(value).replace('"', '""')


def stage_runtime_payload(runtime_zip: Path, staging_root: Path) -> Path:
    payload_root = staging_root / "runtime"
    if payload_root.exists():
        shutil.rmtree(payload_root)
    payload_root.mkdir(parents=True, exist_ok=True)
    with ZipFile(runtime_zip, "r") as zf:
        zf.extractall(payload_root)
    return payload_root


def _build_update_registration_line(
    *,
    channel: str,
    asset_id: str,
    manifest_url: str,
    public_key: str,
    public_key_ring: str,
    key_id: str,
    require_signature: bool,
) -> str:
    params = [
        r'-NoProfile -ExecutionPolicy Bypass -File ""{app}\scripts\windows\register_aas_update_task.ps1""',
        r'-RepoPath ""{app}""',
        r'-InstallRoot ""{app}""',
        f'-Channel ""{_inno_escape(channel)}""',
        r'-CurrentVersion ""auto""',
        f'-AssetId ""{_inno_escape(asset_id)}""',
        f'-Manifest ""{_inno_escape(manifest_url)}""',
    ]
    if public_key:
        params.append(f'-PublicKey ""{_inno_escape(public_key)}""')
    if public_key_ring:
        params.append(f'-PublicKeyRing ""{_inno_escape(public_key_ring)}""')
    if key_id:
        params.append(f'-KeyId ""{_inno_escape(key_id)}""')
    if require_signature:
        params.append("-RequireSignature")
    return (
        'Filename: "powershell.exe"; '
        f'Parameters: "{_inno_escape(" ".join(params))}"; '
        "Flags: runhidden; "
        'StatusMsg: "Registering AAS Self Update scheduled task..."'
    )


def render_inno_script(
    *,
    app_name: str,
    publisher: str,
    version: str,
    source_dir: Path,
    output_dir: Path,
    output_base_filename: str,
    channel: str,
    asset_id: str,
    manifest_url: str,
    public_key: str,
    public_key_ring: str,
    key_id: str,
    require_signature: bool,
    sign_tool_command: str,
) -> str:
    setup_lines = [
        "[Setup]",
        r"AppId={{A7AA39ED-C920-4DA9-8BC5-EAE0C451522E}",
        f"AppName={_inno_escape(app_name)}",
        f"AppVersion={_inno_escape(version)}",
        f"AppPublisher={_inno_escape(publisher)}",
        r"DefaultDirName={autopf}\AAS Hub",
        r"DefaultGroupName=AAS Hub",
        f"OutputDir={_inno_escape(_windows_path(output_dir))}",
        f"OutputBaseFilename={_inno_escape(output_base_filename)}",
        r"ArchitecturesAllowed=x64compatible",
        r"ArchitecturesInstallIn64BitMode=x64compatible",
        r"PrivilegesRequired=admin",
        r"Compression=lzma2",
        r"SolidCompression=yes",
        r"WizardStyle=modern",
        r"DisableProgramGroupPage=yes",
        r"LicenseFile=",
    ]
    if sign_tool_command.strip():
        setup_lines.append(f"SignTool={_inno_escape(sign_tool_command)}")

    script_lines = setup_lines + [
        "",
        "[Languages]",
        'Name: "english"; MessagesFile: "compiler:Default.isl"',
        "",
        "[Tasks]",
        'Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"',
        "",
        "[Files]",
        f'Source: "{_inno_escape(_windows_path(source_dir))}\\*"; DestDir: "{{app}}"; Flags: recursesubdirs createallsubdirs ignoreversion',
        "",
        "[Icons]",
        (
            'Name: "{autoprograms}\\AAS Hub"; Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\start_aas_orchestrator_runtime.ps1"" '
            '-RepoPath ""{app}"" -InstallRoot ""{app}"" -ExecutablePath ""{app}\\AAS Hub.exe"""; '
            'WorkingDir: "{app}"'
        ),
        (
            'Name: "{autodesktop}\\AAS Hub"; Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\start_aas_orchestrator_runtime.ps1"" '
            '-RepoPath ""{app}"" -InstallRoot ""{app}"" -ExecutablePath ""{app}\\AAS Hub.exe"""; '
            'WorkingDir: "{app}"; Tasks: desktopicon'
        ),
        "",
        "[Run]",
        (
            'Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\setup_windows_env.ps1"""; '
            "Flags: runhidden waituntilterminated; "
            'StatusMsg: "Setting up Python environment and dependencies..."'
        ),
        (
            'Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\register_aas_orchestrator_startup_task.ps1"" '
            '-InstallRoot ""{app}"" -ExecutablePath ""{app}\\AAS Hub.exe"" -FallbackRepoPath ""{app}"""; '
            "Flags: runhidden; "
            'StatusMsg: "Registering AAS startup scheduled task..."'
        ),
    ]

    if manifest_url.strip():
        script_lines.append(
            _build_update_registration_line(
                channel=channel,
                asset_id=asset_id,
                manifest_url=manifest_url,
                public_key=public_key,
                public_key_ring=public_key_ring,
                key_id=key_id,
                require_signature=require_signature,
            )
        )

    script_lines.append(
        (
            'Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\start_aas_orchestrator_runtime.ps1"" '
            '-RepoPath ""{app}"" -InstallRoot ""{app}"" -ExecutablePath ""{app}\\AAS Hub.exe"""; '
            "Flags: postinstall skipifsilent nowait; "
            'StatusMsg: "Starting AAS runtime..."'
        )
    )

    script_lines += [
        "",
        "[UninstallRun]",
        (
            'Filename: "powershell.exe"; '
            'Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\\scripts\\windows\\uninstall_aas_scheduled_tasks.ps1"""; '
            "Flags: runhidden; "
            'RunOnceId: "aas-task-cleanup"; '
            'StatusMsg: "Removing AAS scheduled tasks..."'
        ),
    ]

    return "\n".join(script_lines) + "\n"


def _resolve_iscc_path(iscc_path: str) -> Path:
    if iscc_path.strip():
        return Path(iscc_path).resolve()
    return DEFAULT_ISCC_PATH


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build AAS Inno Setup installer")
    parser.add_argument("--version", required=True)
    parser.add_argument("--runtime-zip", required=True)
    parser.add_argument("--output-installer", required=True)
    parser.add_argument("--staging-dir", default="artifacts/releases/installer_staging")
    parser.add_argument("--app-name", default="AAS Hub")
    parser.add_argument("--publisher", default="Aaroneous Automation Suite")
    parser.add_argument("--channel", default="stable")
    parser.add_argument("--asset-id", default="windows-x64")
    parser.add_argument("--manifest-url", default="")
    parser.add_argument("--public-key", default="")
    parser.add_argument("--public-key-ring", default="")
    parser.add_argument("--key-id", default="")
    parser.add_argument("--require-signature", action="store_true")
    parser.add_argument("--sign-tool-command", default="")
    parser.add_argument("--iscc-path", default="")
    parser.add_argument("--compile", action="store_true")
    args = parser.parse_args(argv)

    runtime_zip = Path(str(args.runtime_zip))
    if not runtime_zip.is_absolute():
        runtime_zip = (PROJECT_ROOT / runtime_zip).resolve()
    if not runtime_zip.exists():
        raise FileNotFoundError(runtime_zip)

    output_installer = Path(str(args.output_installer))
    if not output_installer.is_absolute():
        output_installer = (PROJECT_ROOT / output_installer).resolve()
    output_dir = output_installer.parent
    output_base_filename = output_installer.stem

    staging_dir = Path(str(args.staging_dir))
    if not staging_dir.is_absolute():
        staging_dir = (PROJECT_ROOT / staging_dir).resolve()
    staging_dir.mkdir(parents=True, exist_ok=True)

    payload_root = stage_runtime_payload(runtime_zip, staging_dir)
    iss_path = staging_dir / "AASHubInstaller.iss"
    iss_contents = render_inno_script(
        app_name=str(args.app_name),
        publisher=str(args.publisher),
        version=str(args.version),
        source_dir=payload_root,
        output_dir=output_dir,
        output_base_filename=output_base_filename,
        channel=str(args.channel),
        asset_id=str(args.asset_id),
        manifest_url=str(args.manifest_url),
        public_key=str(args.public_key),
        public_key_ring=str(args.public_key_ring),
        key_id=str(args.key_id),
        require_signature=bool(args.require_signature),
        sign_tool_command=str(args.sign_tool_command),
    )
    iss_path.write_text(iss_contents, encoding="utf-8")

    result = {
        "ok": True,
        "iss_path": str(iss_path),
        "payload_root": str(payload_root),
        "output_installer": str(output_installer),
        "compiled": False,
    }

    if args.compile:
        iscc = _resolve_iscc_path(str(args.iscc_path or ""))
        if not iscc.exists():
            raise FileNotFoundError(
                f"Inno Setup compiler not found: {iscc}. Install Inno Setup or pass --iscc-path."
            )
        subprocess.run([str(iscc), str(iss_path)], check=True)
        result["compiled"] = True

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
