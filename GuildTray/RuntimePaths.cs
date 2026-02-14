using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace HandoffTray;

internal sealed class RuntimePaths
{
    private const string DefaultToCodex = "artifacts/handoff/to_codex";
    private const string DefaultFromCodex = "artifacts/handoff/from_codex";
    private const string DefaultReports = "artifacts/handoff/reports";
    private const string DefaultLogs = "artifacts/handoff/logs";
    private const string DefaultStorageRoot = "artifacts/hives/guildtray";
    private const string DefaultInboundTopic = "guildtray.inbox";
    private const string DefaultOutboundTopic = "guildtray.outbox";
    private const string DefaultStatusTopic = "guildtray.status";
    private const string DefaultPluginPath = "plugins";

    public string ToCodexDir { get; }
    public string FromCodexDir { get; }
    public string ReportsDir { get; }
    public string LogsDir { get; }
    public string HiveStorageRoot { get; }
    public string HiveInboxDir { get; }
    public string HiveOutboxDir { get; }
    public string HiveStatusDir { get; }
    public string InboundTopic { get; }
    public string OutboundTopic { get; }
    public string StatusTopic { get; }
    public IReadOnlyList<string> PluginDirs { get; }

    private RuntimePaths(
        string toCodexDir,
        string fromCodexDir,
        string reportsDir,
        string logsDir,
        string hiveStorageRoot,
        string inboundTopic,
        string outboundTopic,
        string statusTopic,
        IReadOnlyList<string> pluginDirs)
    {
        ToCodexDir = toCodexDir;
        FromCodexDir = fromCodexDir;
        ReportsDir = reportsDir;
        LogsDir = logsDir;
        HiveStorageRoot = hiveStorageRoot;
        HiveInboxDir = Path.Combine(hiveStorageRoot, "inbox");
        HiveOutboxDir = Path.Combine(hiveStorageRoot, "outbox");
        HiveStatusDir = Path.Combine(hiveStorageRoot, "status");
        InboundTopic = inboundTopic;
        OutboundTopic = outboundTopic;
        StatusTopic = statusTopic;
        PluginDirs = pluginDirs;
    }

    public static RuntimePaths Load(string root)
    {
        var hiveManifestPath = Path.Combine(root, "aas-hive.json");
        var moduleManifestPath = Path.Combine(root, "aas-module.json");

        var toCodexPath = DefaultToCodex;
        var fromCodexPath = DefaultFromCodex;
        var reportsPath = DefaultReports;
        var logsPath = DefaultLogs;
        var storageRoot = DefaultStorageRoot;
        var inboundTopic = DefaultInboundTopic;
        var outboundTopic = DefaultOutboundTopic;
        var statusTopic = DefaultStatusTopic;
        var pluginPaths = new List<string>();

        if (File.Exists(hiveManifestPath))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(hiveManifestPath));
            var hiveRoot = doc.RootElement;
            toCodexPath = ReadString(hiveRoot, DefaultToCodex, "handoff", "to_codex_dir");
            fromCodexPath = ReadString(hiveRoot, DefaultFromCodex, "handoff", "from_codex_dir");
            reportsPath = ReadString(hiveRoot, DefaultReports, "handoff", "reports_dir");
            logsPath = ReadString(hiveRoot, DefaultLogs, "handoff", "logs_dir");
            storageRoot = ReadString(hiveRoot, DefaultStorageRoot, "communication", "storage_root");
            inboundTopic = ReadString(hiveRoot, DefaultInboundTopic, "communication", "io", "inbound_topic");
            outboundTopic = ReadString(hiveRoot, DefaultOutboundTopic, "communication", "io", "outbound_topic");
            statusTopic = ReadString(hiveRoot, DefaultStatusTopic, "communication", "io", "status_topic");
        }

        if (File.Exists(moduleManifestPath))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(moduleManifestPath));
            var moduleRoot = doc.RootElement;
            pluginPaths = ReadStringArray(moduleRoot, "plugins", "paths");
        }

        if (pluginPaths.Count == 0)
        {
            pluginPaths.Add(DefaultPluginPath);
        }

        var uniquePluginDirs = pluginPaths
            .Where(path => !string.IsNullOrWhiteSpace(path))
            .Select(path => ResolvePath(root, path))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();

        return new RuntimePaths(
            toCodexDir: ResolvePath(root, toCodexPath),
            fromCodexDir: ResolvePath(root, fromCodexPath),
            reportsDir: ResolvePath(root, reportsPath),
            logsDir: ResolvePath(root, logsPath),
            hiveStorageRoot: ResolvePath(root, storageRoot),
            inboundTopic: inboundTopic,
            outboundTopic: outboundTopic,
            statusTopic: statusTopic,
            pluginDirs: uniquePluginDirs
        );
    }

    public void EnsureDirectories()
    {
        Directory.CreateDirectory(ToCodexDir);
        Directory.CreateDirectory(FromCodexDir);
        Directory.CreateDirectory(ReportsDir);
        Directory.CreateDirectory(LogsDir);
        Directory.CreateDirectory(HiveStorageRoot);
        Directory.CreateDirectory(HiveInboxDir);
        Directory.CreateDirectory(HiveOutboxDir);
        Directory.CreateDirectory(HiveStatusDir);

        foreach (var pluginDir in PluginDirs)
        {
            Directory.CreateDirectory(pluginDir);
        }
    }

    private static string ResolvePath(string root, string path)
    {
        if (Path.IsPathRooted(path))
        {
            return Path.GetFullPath(path);
        }
        return Path.GetFullPath(Path.Combine(root, path));
    }

    private static string ReadString(JsonElement root, string fallback, params string[] segments)
    {
        var current = root;
        foreach (var segment in segments)
        {
            if (current.ValueKind != JsonValueKind.Object || !current.TryGetProperty(segment, out current))
            {
                return fallback;
            }
        }
        if (current.ValueKind != JsonValueKind.String)
        {
            return fallback;
        }
        var value = current.GetString();
        return string.IsNullOrWhiteSpace(value) ? fallback : value.Trim();
    }

    private static List<string> ReadStringArray(JsonElement root, params string[] segments)
    {
        var current = root;
        foreach (var segment in segments)
        {
            if (current.ValueKind != JsonValueKind.Object || !current.TryGetProperty(segment, out current))
            {
                return new List<string>();
            }
        }

        if (current.ValueKind != JsonValueKind.Array)
        {
            return new List<string>();
        }

        var values = new List<string>();
        foreach (var item in current.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.String)
            {
                continue;
            }
            var value = item.GetString();
            if (!string.IsNullOrWhiteSpace(value))
            {
                values.Add(value.Trim());
            }
        }

        return values;
    }
}
