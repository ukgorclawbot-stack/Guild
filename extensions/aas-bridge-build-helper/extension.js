const vscode = require("vscode");
const fs = require("fs/promises");
const path = require("path");

const DEFAULT_CONFIG = {
  stopOnFailure: true,
  timeoutSec: 120,
  commands: [
    { name: "format (black)", command: "python3 -m black ." },
    { name: "lint (flake8)", command: "python3 -m flake8 ." },
    { name: "typecheck (mypy)", command: "python3 -m mypy ." },
    { name: "tests (pytest)", command: "python3 -m pytest" }
  ]
};

async function getBridgeApi() {
  const ext = vscode.extensions.getExtension("local.aas-bridge");
  if (!ext) {
    throw new Error("AAS Bridge extension (local.aas-bridge) is not installed");
  }
  const api = await ext.activate();
  if (!api || typeof api.tool !== "function") {
    throw new Error("AAS Bridge API is unavailable or disabled");
  }
  return api;
}

async function loadConfig(workspaceRoot, output) {
  const configPath = path.join(workspaceRoot, "config", "aas_build_helper.json");
  try {
    const raw = await fs.readFile(configPath, "utf8");
    const parsed = JSON.parse(raw);
    return { config: normalizeConfig(parsed), source: configPath };
  } catch (err) {
    if (output) {
      output.appendLine(`Using defaults (config not found or invalid): ${configPath}`);
    }
    return { config: DEFAULT_CONFIG, source: "defaults" };
  }
}

function normalizeConfig(config) {
  if (!config || typeof config !== "object") {
    return DEFAULT_CONFIG;
  }
  const commands = Array.isArray(config.commands)
    ? config.commands
        .map((item) => {
          if (!item || typeof item !== "object") {
            return null;
          }
          const command = typeof item.command === "string" ? item.command.trim() : "";
          if (!command) {
            return null;
          }
          return {
            name: typeof item.name === "string" && item.name.trim()
              ? item.name.trim()
              : command,
            command,
            timeoutSec:
              typeof item.timeoutSec === "number" && item.timeoutSec > 0
                ? item.timeoutSec
                : undefined
          };
        })
        .filter(Boolean)
    : [];

  return {
    stopOnFailure:
      typeof config.stopOnFailure === "boolean"
        ? config.stopOnFailure
        : DEFAULT_CONFIG.stopOnFailure,
    timeoutSec:
      typeof config.timeoutSec === "number" && config.timeoutSec > 0
        ? config.timeoutSec
        : DEFAULT_CONFIG.timeoutSec,
    commands: commands.length ? commands : DEFAULT_CONFIG.commands
  };
}

async function writeReport(workspaceRoot, report) {
  const outDir = path.join(workspaceRoot, "artifacts", "aas_build_helper");
  const outPath = path.join(outDir, "last_run.json");
  await fs.mkdir(outDir, { recursive: true });
  await fs.writeFile(outPath, JSON.stringify(report, null, 2), "utf8");
  return outPath;
}

async function runSanity(output) {
  output.clear();
  output.appendLine("AAS Bridge Build Helper: API sanity");
  const api = await getBridgeApi();
  const result = await api.tool("dir", { timeoutSec: 30 });
  output.appendLine(`exit_code: ${result.exit_code}`);
  if (result.stdout) {
    output.appendLine(result.stdout);
  }
  if (result.stderr) {
    output.appendLine(result.stderr);
  }
  output.show(true);

  const workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri?.fsPath;
  if (workspaceRoot) {
    await writeReport(workspaceRoot, {
      timestamp: new Date().toISOString(),
      mode: "sanity",
      result
    });
  }
}

async function runBuild(output) {
  output.clear();
  output.appendLine("AAS Bridge Build Helper: run");

  const workspaceRoot = vscode.workspace.workspaceFolders?.[0]?.uri?.fsPath;
  if (!workspaceRoot) {
    throw new Error("No workspace folder is open");
  }

  const api = await getBridgeApi();
  const { config, source } = await loadConfig(workspaceRoot, output);

  output.appendLine(`Config source: ${source}`);
  output.appendLine(`Commands: ${config.commands.length}`);
  output.appendLine("");

  const results = [];
  let ok = true;

  for (const step of config.commands) {
    output.appendLine(`> ${step.name}`);
    output.appendLine(`  $ ${step.command}`);
    const timeoutSec = step.timeoutSec || config.timeoutSec;
    const result = await api.tool(step.command, { timeoutSec });
    results.push({
      name: step.name,
      command: step.command,
      timeoutSec,
      exit_code: result.exit_code,
      stdout: result.stdout,
      stderr: result.stderr
    });

    output.appendLine(`  exit_code: ${result.exit_code}`);
    if (result.stdout) {
      output.appendLine(result.stdout);
    }
    if (result.stderr) {
      output.appendLine(result.stderr);
    }
    output.appendLine("");

    if (result.exit_code !== 0) {
      ok = false;
      if (config.stopOnFailure) {
        output.appendLine("Stopping on first failure.");
        break;
      }
    }
  }

  const report = {
    timestamp: new Date().toISOString(),
    mode: "build",
    ok,
    configSource: source,
    commands: results
  };

  const reportPath = await writeReport(workspaceRoot, report);
  output.appendLine(`Report written: ${reportPath}`);
  output.show(true);

  if (!ok) {
    vscode.window.showErrorMessage("AAS build helper finished with failures.");
  } else {
    vscode.window.showInformationMessage("AAS build helper completed successfully.");
  }
}

function activate(context) {
  const output = vscode.window.createOutputChannel("AAS Build Helper");
  context.subscriptions.push(output);

  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridgeBuildHelper.sanity", async () => {
      try {
        await runSanity(output);
      } catch (err) {
        output.appendLine(`Error: ${err && err.message ? err.message : String(err)}`);
        output.show(true);
        vscode.window.showErrorMessage("AAS build helper sanity check failed.");
      }
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("aasBridgeBuildHelper.run", async () => {
      try {
        await runBuild(output);
      } catch (err) {
        output.appendLine(`Error: ${err && err.message ? err.message : String(err)}`);
        output.show(true);
        vscode.window.showErrorMessage("AAS build helper failed to run.");
      }
    })
  );
}

function deactivate() {}

module.exports = {
  activate,
  deactivate
};
