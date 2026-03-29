#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::{
    env,
    fs,
    path::{Path, PathBuf},
    process::Command,
};
use tauri::{
    menu::MenuBuilder,
    tray::TrayIconBuilder,
    AppHandle, Emitter, Manager, WindowEvent,
};

const CONFIG_FILE_NAME: &str = "aas_mission_control.json";
const HUB_PID_RELATIVE: &str = "artifacts/hub.pid";
const LOGS_DIR_RELATIVE: &str = "artifacts";
const TRAY_STATE_RELATIVE: &str = "artifacts/tray_state.json";
const HUB_SYSTEMD_UNIT: &str = "aas-hub";

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
struct AppConfig {
    api_base_url: Option<String>,
    workspace_root: Option<String>,
}

#[derive(Clone, Debug, Serialize)]
struct HubStatus {
    workspace_root: Option<String>,
    pid: Option<u32>,
    pid_file: Option<String>,
    running: bool,
    error: Option<String>,
}

fn config_path(app: &AppHandle) -> Result<PathBuf, String> {
    let base = app
        .path()
        .app_config_dir()
        .map_err(|err| err.to_string())?;
    fs::create_dir_all(&base).map_err(|err| err.to_string())?;
    Ok(base.join(CONFIG_FILE_NAME))
}

fn load_config(app: &AppHandle) -> AppConfig {
    let path = match config_path(app) {
        Ok(path) => path,
        Err(_) => return AppConfig::default(),
    };
    let raw = fs::read_to_string(path).unwrap_or_default();
    serde_json::from_str(&raw).unwrap_or_default()
}

fn save_config(app: &AppHandle, config: &AppConfig) -> Result<(), String> {
    let path = config_path(app)?;
    let payload = serde_json::to_string_pretty(config).map_err(|err| err.to_string())?;
    fs::write(path, payload).map_err(|err| err.to_string())
}

fn find_workspace_root(start: &Path) -> Option<PathBuf> {
    for candidate in start.ancestors() {
        if candidate.join("hub.py").exists() {
            return Some(candidate.to_path_buf());
        }
    }
    None
}

fn resolve_workspace_root(app: &AppHandle) -> Option<PathBuf> {
    let config = load_config(app);
    if let Some(root) = config.workspace_root.as_ref() {
        let path = normalize_windows_path(root);
        if path.join("hub.py").exists() {
            return Some(path);
        }
    }
    if let Ok(root) = env::var("AAS_WORKSPACE_ROOT") {
        let path = normalize_windows_path(&root);
        if path.join("hub.py").exists() {
            return Some(path);
        }
    }
    if let Ok(current) = env::current_dir() {
        if let Some(found) = find_workspace_root(&current) {
            return Some(found);
        }
    }
    if let Ok(resource_dir) = app.path().resource_dir() {
        if let Some(found) = find_workspace_root(&resource_dir) {
            return Some(found);
        }
    }
    None
}

fn normalize_windows_path(raw: &str) -> PathBuf {
    #[cfg(target_os = "windows")]
    {
        let trimmed = raw.trim();
        let bytes = trimmed.as_bytes();
        if bytes.len() >= 3 && bytes[1] == b':' && bytes[2] != b'\\' && bytes[2] != b'/' {
            let mut fixed = String::with_capacity(trimmed.len() + 1);
            fixed.push_str(&trimmed[0..2]);
            fixed.push('\\');
            fixed.push_str(&trimmed[2..]);
            return PathBuf::from(fixed);
        }
        return PathBuf::from(trimmed);
    }
    #[cfg(not(target_os = "windows"))]
    {
        PathBuf::from(raw.trim())
    }
}

fn wsl_enabled() -> bool {
    matches!(
        env::var("AAS_HUB_WSL").unwrap_or_default().to_lowercase().as_str(),
        "1" | "true" | "yes"
    )
}

#[cfg(target_os = "windows")]
fn wsl_systemctl(action: &str) -> Result<std::process::Output, String> {
    let command = format!("systemctl --user {} {}", action, HUB_SYSTEMD_UNIT);
    Command::new("wsl.exe")
        .args(["-e", "bash", "-lc", &command])
        .output()
        .map_err(|err| err.to_string())
}

#[cfg(not(target_os = "windows"))]
fn wsl_systemctl(_action: &str) -> Result<std::process::Output, String> {
    Err("WSL mode is only supported on Windows.".to_string())
}

fn wsl_is_active() -> Result<bool, String> {
    let output = wsl_systemctl("is-active")?;
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_string();
    if output.status.success() {
        return Ok(stdout == "active");
    }
    if !stdout.is_empty() {
        return Ok(stdout == "active");
    }
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
    if !stderr.is_empty() {
        return Err(stderr);
    }
    Err("WSL systemctl is-active failed.".to_string())
}

fn wsl_systemctl_action(action: &str) -> Result<(), String> {
    let output = wsl_systemctl(action)?;
    if output.status.success() {
        return Ok(());
    }
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
    if !stderr.is_empty() {
        return Err(stderr);
    }
    let stdout = String::from_utf8_lossy(&output.stdout).trim().to_string();
    if !stdout.is_empty() {
        return Err(stdout);
    }
    Err(format!("WSL systemctl {} failed.", action))
}

fn hub_pid_path(root: &Path) -> PathBuf {
    root.join(HUB_PID_RELATIVE)
}

fn read_hub_pid(path: &Path) -> Option<u32> {
    let raw = fs::read_to_string(path).ok()?;
    raw.trim().parse::<u32>().ok()
}

fn is_pid_alive(pid: u32) -> bool {
    #[cfg(target_os = "windows")]
    {
        let filter = format!("PID eq {}", pid);
        if let Ok(output) = Command::new("tasklist").args(["/FI", &filter]).output() {
            if output.status.success() {
                let stdout = String::from_utf8_lossy(&output.stdout);
                return stdout.contains(&pid.to_string());
            }
        }
        false
    }
    #[cfg(not(target_os = "windows"))]
    {
        Command::new("kill")
            .arg("-0")
            .arg(pid.to_string())
            .status()
            .map(|status| status.success())
            .unwrap_or(false)
    }
}

fn resolve_hub_python(root: &Path) -> String {
    if let Ok(value) = env::var("AAS_HUB_PYTHON") {
        let trimmed = value.trim();
        if !trimmed.is_empty() {
            return trimmed.to_string();
        }
    }
    let venv_roots = [".venv", ".venv_win", ".venv_wsl", ".venv-local-agent"];
    #[cfg(target_os = "windows")]
    let rel_paths = ["Scripts\\python.exe", "Scripts\\pythonw.exe", "bin\\python"];
    #[cfg(not(target_os = "windows"))]
    let rel_paths = ["bin/python", "Scripts/python.exe"];
    for venv in venv_roots {
        for rel in rel_paths {
            let candidate = root.join(venv).join(rel);
            if candidate.exists() {
                return candidate.display().to_string();
            }
        }
    }
    "python".to_string()
}

fn tray_state_path(root: &Path) -> PathBuf {
    root.join(TRAY_STATE_RELATIVE)
}

fn load_tray_dnd(root: &Path) -> bool {
    let path = tray_state_path(root);
    let raw = match fs::read_to_string(path) {
        Ok(raw) => raw,
        Err(_) => return false,
    };
    let value: Value = match serde_json::from_str(&raw) {
        Ok(value) => value,
        Err(_) => return false,
    };
    value.get("dnd").and_then(Value::as_bool).unwrap_or(false)
}

fn save_tray_dnd(root: &Path, enabled: bool) -> Result<(), String> {
    let path = tray_state_path(root);
    let value = match fs::read_to_string(&path) {
        Ok(raw) => serde_json::from_str::<Value>(&raw).unwrap_or(Value::Object(Map::new())),
        Err(_) => Value::Object(Map::new()),
    };
    let mut map = match value {
        Value::Object(map) => map,
        _ => Map::new(),
    };
    map.insert("dnd".to_string(), Value::Bool(enabled));
    let payload = serde_json::to_string_pretty(&Value::Object(map)).map_err(|err| err.to_string())?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|err| err.to_string())?;
    }
    fs::write(path, payload).map_err(|err| err.to_string())
}

fn spawn_hub(root: &Path) -> Result<(), String> {
    let python = resolve_hub_python(root);
    Command::new(python)
        .arg("hub.py")
        .current_dir(root)
        .spawn()
        .map(|_| ())
        .map_err(|err| err.to_string())
}

fn kill_pid(pid: u32) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        Command::new("taskkill")
            .args(["/PID", &pid.to_string(), "/T", "/F"])
            .status()
            .map_err(|err| err.to_string())?;
        return Ok(());
    }
    #[cfg(not(target_os = "windows"))]
    {
        Command::new("kill")
            .arg("-TERM")
            .arg(pid.to_string())
            .status()
            .map_err(|err| err.to_string())?;
        Ok(())
    }
}

fn open_path(path: &Path) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        Command::new("explorer")
            .arg(path)
            .spawn()
            .map(|_| ())
            .map_err(|err| err.to_string())
    }
    #[cfg(target_os = "macos")]
    {
        Command::new("open")
            .arg(path)
            .spawn()
            .map(|_| ())
            .map_err(|err| err.to_string())
    }
    #[cfg(all(not(target_os = "windows"), not(target_os = "macos")))]
    {
        Command::new("xdg-open")
            .arg(path)
            .spawn()
            .map(|_| ())
            .map_err(|err| err.to_string())
    }
}

#[tauri::command]
fn get_app_config(app: AppHandle) -> Result<AppConfig, String> {
    Ok(load_config(&app))
}

#[tauri::command]
fn set_app_config(app: AppHandle, config: AppConfig) -> Result<AppConfig, String> {
    save_config(&app, &config)?;
    Ok(config)
}

#[tauri::command]
fn hub_status(app: AppHandle) -> Result<HubStatus, String> {
    let root = resolve_workspace_root(&app);
    if wsl_enabled() {
        let running = match wsl_is_active() {
            Ok(active) => active,
            Err(err) => {
                return Ok(HubStatus {
                    workspace_root: root.map(|path| path.display().to_string()),
                    pid: None,
                    pid_file: None,
                    running: false,
                    error: Some(err),
                });
            }
        };
        return Ok(HubStatus {
            workspace_root: root.map(|path| path.display().to_string()),
            pid: None,
            pid_file: None,
            running,
            error: None,
        });
    }

    let pid_file = root.as_ref().map(|path| hub_pid_path(path));
    let pid = pid_file.as_ref().and_then(|path| read_hub_pid(path));
    let running = pid.map(is_pid_alive).unwrap_or(false);
    Ok(HubStatus {
        workspace_root: root.map(|path| path.display().to_string()),
        pid,
        pid_file: pid_file.map(|path| path.display().to_string()),
        running,
        error: None,
    })
}

#[tauri::command]
fn hub_start(app: AppHandle) -> Result<(), String> {
    if wsl_enabled() {
        return wsl_systemctl_action("start");
    }
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    let pid_file = hub_pid_path(&root);
    if pid_file.exists() {
        if let Some(pid) = read_hub_pid(&pid_file) {
            if is_pid_alive(pid) {
                return Ok(());
            }
        }
        let _ = fs::remove_file(&pid_file);
    }
    spawn_hub(&root)
}

#[tauri::command]
fn hub_stop(app: AppHandle) -> Result<(), String> {
    if wsl_enabled() {
        return wsl_systemctl_action("stop");
    }
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    let pid_file = hub_pid_path(&root);
    let pid = read_hub_pid(&pid_file).ok_or("Hub PID not found")?;
    if is_pid_alive(pid) {
        kill_pid(pid)?;
    }
    let _ = fs::remove_file(&pid_file);
    Ok(())
}

#[tauri::command]
fn hub_restart(app: AppHandle) -> Result<(), String> {
    if wsl_enabled() {
        return wsl_systemctl_action("restart");
    }
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    let pid_file = hub_pid_path(&root);
    if let Some(pid) = read_hub_pid(&pid_file) {
        if is_pid_alive(pid) {
            let _ = kill_pid(pid);
        }
        let _ = fs::remove_file(&pid_file);
    }
    spawn_hub(&root)
}

#[tauri::command]
fn open_logs_dir(app: AppHandle) -> Result<(), String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    open_path(&root.join(LOGS_DIR_RELATIVE))
}

#[tauri::command]
fn open_workspace_dir(app: AppHandle) -> Result<(), String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    open_path(&root)
}

#[tauri::command]
fn open_guild_board(app: AppHandle) -> Result<(), String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    let artifacts_board = root.join("artifacts").join("guild").join("ACTIVE_TASKS.md");
    let guild_board = root.join("guild").join("ACTIVE_TASKS.md");
    if artifacts_board.exists() {
        return open_path(&artifacts_board);
    }
    if guild_board.exists() {
        return open_path(&guild_board);
    }
    let artifacts_dir = root.join("artifacts").join("guild");
    if artifacts_dir.exists() {
        return open_path(&artifacts_dir);
    }
    let guild_dir = root.join("guild");
    if guild_dir.exists() {
        return open_path(&guild_dir);
    }
    Err("Guild board not found".to_string())
}

#[tauri::command]
fn tray_get_dnd(app: AppHandle) -> Result<bool, String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    Ok(load_tray_dnd(&root))
}

#[tauri::command]
fn tray_set_dnd(app: AppHandle, enabled: bool) -> Result<bool, String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    save_tray_dnd(&root, enabled)?;
    Ok(enabled)
}

fn tray_toggle_dnd(app: AppHandle) -> Result<bool, String> {
    let root = resolve_workspace_root(&app).ok_or("Workspace root not found")?;
    let next = !load_tray_dnd(&root);
    save_tray_dnd(&root, next)?;
    Ok(next)
}

#[derive(Clone, Debug, Serialize, Deserialize)]
struct WindowSpawnOptions {
    label: String,
    title: String,
    url: String,
    width: f64,
    height: f64,
    x: Option<f64>,
    y: Option<f64>,
    resizable: bool,
    #[serde(default = "default_true")]
    decorations: bool,
    #[serde(default)]
    transparent: bool,
    #[serde(default)]
    always_on_top: bool,
}

fn default_true() -> bool {
    true
}

#[tauri::command]
async fn spawn_window(app: AppHandle, options: WindowSpawnOptions) -> Result<(), String> {
    let mut window_builder = tauri::WebviewWindowBuilder::new(
        &app,
        &options.label,
        tauri::WebviewUrl::App(options.url.clone().into()),
    )
    .title(options.title)
    .inner_size(options.width, options.height)
    .resizable(options.resizable)
    .decorations(options.decorations)
    .transparent(options.transparent)
    .always_on_top(options.always_on_top);

    if let (Some(x), Some(y)) = (options.x, options.y) {
        window_builder = window_builder.position(x, y);
    }

    if let Some(window) = app.get_webview_window(&options.label) {
        window.emit("aas://window-context-update", &options.url).map_err(|e| e.to_string())?;
        window.show().map_err(|e| e.to_string())?;
        window.set_focus().map_err(|e| e.to_string())?;
        return Ok(());
    }

    window_builder.build().map_err(|e| e.to_string())?;
    Ok(())
}

#[tauri::command]
async fn dismiss_window(app: AppHandle, label: String) -> Result<(), String> {
    if let Some(window) = app.get_webview_window(&label) {
        window.close().map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
async fn focus_window(app: AppHandle, label: String) -> Result<(), String> {
    if let Some(window) = app.get_webview_window(&label) {
        window.show().map_err(|e| e.to_string())?;
        window.set_focus().map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
async fn set_window_position(app: AppHandle, label: String, x: f64, y: f64) -> Result<(), String> {
    if let Some(window) = app.get_webview_window(&label) {
        window
            .set_position(tauri::Position::Physical(tauri::PhysicalPosition {
                x: x as i32,
                y: y as i32,
            }))
            .map_err(|e| e.to_string())?;
    }
    Ok(())
}

fn main() {
    let disable_tray = env::var_os("AAS_DISABLE_TRAY").is_some();

    tauri::Builder::default()
        .setup(move |app| {
            if disable_tray {
                return Ok(());
            }

            let tray_menu = MenuBuilder::new(app)
                .text("show", "Show Mission Control")
                .text("hide", "Hide")
                .separator()
                .text("open_workspace", "Open Workspace")
                .text("open_logs", "Open Logs")
                .text("open_guild", "Open Guild Board")
                .separator()
                .text("hub_start", "Start Hub")
                .text("hub_stop", "Stop Hub")
                .text("hub_restart", "Restart Hub")
                .text("toggle_dnd", "Toggle DND")
                .separator()
                .text("quit", "Quit")
                .build()?;

            let mut tray = TrayIconBuilder::with_id("main")
                .menu(&tray_menu)
                .tooltip("AAS Mission Control")
                .on_menu_event(|app, event| {
                    let id = event.id().0.as_str();
                    match id {
                        "show" => {
                            if let Some(window) = app.get_webview_window("main") {
                                let _ = window.show();
                                let _ = window.set_focus();
                            }
                        }
                        "hide" => {
                            if let Some(window) = app.get_webview_window("main") {
                                let _ = window.hide();
                            }
                        }
                        "open_workspace" => {
                            let _ = open_workspace_dir(app.clone());
                        }
                        "open_logs" => {
                            let _ = open_logs_dir(app.clone());
                        }
                        "open_guild" => {
                            let _ = open_guild_board(app.clone());
                        }
                        "hub_start" => {
                            let _ = hub_start(app.clone());
                        }
                        "hub_stop" => {
                            let _ = hub_stop(app.clone());
                        }
                        "hub_restart" => {
                            let _ = hub_restart(app.clone());
                        }
                        "toggle_dnd" => {
                            let _ = tray_toggle_dnd(app.clone());
                        }
                        "quit" => {
                            app.exit(0);
                        }
                        _ => {}
                    }
                });

            if let Some(icon) = app.default_window_icon().cloned() {
                tray = tray.icon(icon);
            }
            tray.build(app)?;

            Ok(())
        })
        .on_window_event(move |window, event| {
            if disable_tray {
                return;
            }
            if let WindowEvent::CloseRequested { api, .. } = event {
                let _ = window.hide();
                api.prevent_close();
                let _ = window.emit("aas://window-hidden", ());
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_app_config,
            set_app_config,
            hub_status,
            hub_start,
            hub_stop,
            hub_restart,
            open_logs_dir,
            open_workspace_dir,
            open_guild_board,
            tray_get_dnd,
            tray_set_dnd,
            spawn_window,
            dismiss_window,
            focus_window,
            set_window_position
        ])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
