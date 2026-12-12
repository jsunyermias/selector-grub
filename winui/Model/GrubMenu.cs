using System.Collections.Specialized;
using System.Text;
using System.Text.RegularExpressions;

using static SelectorGrub.Localization;

namespace SelectorGrub.Model;

public sealed class BootEntry
{
    public required string Id { get; init; }
    public required string Leaf { get; init; }
    public required string Title { get; init; }
    public required string Type { get; init; }
    public required string Label { get; init; }
    public required string Variant { get; init; }
    public string Kernel { get; init; } = "";
    public string Mode { get; init; } = "";
    public required string Icon { get; init; }
    public required string[] Identity { get; init; }
    public bool Simple { get; init; }

    /// <summary>Valor que se guarda en el bloque de entorno de GRUB.</summary>
    public string Target { get; set; } = "";

    /// <summary>Clave de la variante en entradas.json.</summary>
    public string Key { get; set; } = "";
}

public sealed class BootGroup
{
    public required string Key { get; init; }
    public required string Label { get; init; }
    public required string Icon { get; init; }
    public required List<BootEntry> Variants { get; init; }
    public required string DefaultSection { get; init; }
    public BootEntry Entry => Variants[0];
}

/// <summary>Lectura de menuentries.txt. Formato compartido con el selector de Kubuntu.</summary>
public static partial class GrubMenu
{
    public static readonly UTF8Encoding Utf8 = new(false, true);

    [GeneratedRegex("^id=(.+)$")] private static partial Regex IdLine();
    [GeneratedRegex("^(title|os|group|group_label|kernel|mode)=(.*)$")] private static partial Regex FieldLine();
    [GeneratedRegex("^(?:osprober-)?gnulinux-simple-")] private static partial Regex SimpleLeaf();
    [GeneratedRegex("^((?:osprober-)?gnulinux)-(.+)-(advanced|recovery)-(.+)$")] private static partial Regex KernelLeaf();
    [GeneratedRegex("^((?:osprober-)?gnulinux)-(simple|advanced)-(.+)$")] private static partial Regex LinuxPart();
    [GeneratedRegex(@"^Memory test \((.*)\)$")] private static partial Regex MemtestTitle();

    public static List<BootEntry> ReadEntries(string path)
    {
        var result = new List<BootEntry>();
        Dictionary<string, string>? fields = null;
        foreach (string line in File.ReadAllLines(path, Utf8))
        {
            var id = IdLine().Match(line);
            if (id.Success)
            {
                fields = new() { ["id"] = id.Groups[1].Value };
                continue;
            }
            if (fields is null) continue;
            var field = FieldLine().Match(line);
            if (!field.Success) continue;
            fields[field.Groups[1].Value] = field.Groups[2].Value;
            if (fields.ContainsKey("title") && fields.ContainsKey("os"))
            {
                string entryId = fields["id"];
                if (entryId.Split('>').All(part => part.Trim().Length > 0))
                {
                    string title = fields["title"].Length > 0 ? fields["title"] : entryId;
                    result.Add(CreateEntry(entryId, title, fields["os"],
                        fields.GetValueOrDefault("group"), fields.GetValueOrDefault("group_label"),
                        fields.GetValueOrDefault("kernel"), fields.GetValueOrDefault("mode")));
                }
                fields = null;
            }
        }
        return result;
    }

    public static BootEntry CreateEntry(string id, string title, string type,
        string? group = null, string? groupLabel = null, string? kernelVersion = null, string? bootMode = null)
    {
        string[] path = id.Split('>');
        string leaf = path[^1];
        string label = title.Split(", with Linux ", 2)[0];
        string variant = title;
        string kernel = "";
        string mode = "";
        string icon = "equipo";
        string[] identity = ["entry", id];
        bool simple = SimpleLeaf().IsMatch(leaf);
        if (simple) variant = Tr("normal_boot");

        var kernelMatch = KernelLeaf().Match(leaf);
        if (kernelMatch.Success)
        {
            kernel = kernelMatch.Groups[2].Value;
            bool recovery = kernelMatch.Groups[3].Value == "recovery";
            mode = Tr(recovery ? "recovery" : "normal");
            identity = ["linux", .. path[..^1], kernelMatch.Groups[1].Value, kernelMatch.Groups[4].Value];
            variant = $"Linux {kernel}";
            if (recovery) variant += $" · {mode}";
        }
        for (int i = 0; i < path.Length; i++)
        {
            var part = LinuxPart().Match(path[i]);
            if (part.Success)
            {
                identity = ["linux", .. path[..i], part.Groups[1].Value, part.Groups[3].Value];
                break;
            }
        }

        switch (type)
        {
            case "Windows":
                icon = "windows";
                if (title.StartsWith("Windows Boot Manager", StringComparison.OrdinalIgnoreCase)) label = "Windows";
                break;
            case "Linux":
                icon = "linux";
                break;
            case "UEFI":
                icon = "firmware";
                if (leaf == "uefi-firmware") label = "UEFI";
                break;
            case "Memtest":
                icon = "memoria";
                label = "Memtest";
                if (leaf.StartsWith("memtest", StringComparison.OrdinalIgnoreCase)) identity = ["memtest", .. path[..^1]];
                var memtest = MemtestTitle().Match(title);
                if (memtest.Success) variant = memtest.Groups[1].Value.Replace("serial console", Tr("serial_console"));
                break;
        }

        string lower = title.ToLowerInvariant().Replace("arch linux", "archlinux");
        foreach (string distribution in new[] { "kubuntu", "ubuntu", "debian", "fedora", "archlinux" })
        {
            if (lower.Contains(distribution))
            {
                icon = distribution;
                break;
            }
        }
        if (label == "Kubuntu GNU/Linux") label = "Kubuntu";
        if (!string.IsNullOrEmpty(group)) identity = ["explicit", .. path[..^1], group];
        if (!string.IsNullOrEmpty(groupLabel)) label = groupLabel;
        if (!string.IsNullOrEmpty(kernelVersion))
        {
            kernel = kernelVersion;
            bool recovery = bootMode == "recovery";
            mode = Tr(recovery ? "recovery" : "normal");
            variant = recovery ? $"Linux {kernel} · {mode}" : $"Linux {kernel}";
        }

        return new BootEntry
        {
            Id = id, Leaf = leaf, Target = id, Title = title, Type = type, Label = label, Variant = variant,
            Kernel = kernel, Mode = mode, Icon = icon, Identity = identity, Simple = simple,
        };
    }

    public static List<BootGroup> GroupEntries(IEnumerable<BootEntry> entries)
    {
        var unique = new HashSet<string>(StringComparer.Ordinal);
        var idCount = new Dictionary<string, int>(StringComparer.Ordinal);
        var distinct = new List<BootEntry>();
        foreach (var entry in entries)
        {
            if (unique.Add(Key([entry.Id, entry.Title, entry.Type])))
            {
                idCount[entry.Id] = idCount.GetValueOrDefault(entry.Id) + 1;
                distinct.Add(entry);
            }
        }

        var order = new List<string>();
        var groups = new Dictionary<string, List<BootEntry>>(StringComparer.Ordinal);
        foreach (var entry in distinct)
        {
            // Si GRUB repite un id, se arranca por título, que sí es único.
            if (idCount[entry.Id] > 1)
            {
                string prefix = entry.Id[..^entry.Leaf.Length];
                entry.Target = prefix + entry.Title;
            }
            string[] identity = entry.Identity[0] == "entry" ? ["entry", entry.Target] : entry.Identity;
            string key = Key(identity);
            if (!groups.TryGetValue(key, out var variants))
            {
                variants = [];
                groups[key] = variants;
                order.Add(key);
            }
            entry.Key = Key(["variant", key, entry.Target]);
            if (entry.Simple) variants.Insert(0, entry); else variants.Add(entry);
        }

        return order.Select(key =>
        {
            var variants = groups[key];
            var first = variants[0];
            return new BootGroup
            {
                Key = key, Label = first.Label, Icon = first.Icon, Variants = variants,
                DefaultSection = first.Type is "Memtest" or "UEFI" ? "secondary" : "main",
            };
        }).ToList();
    }

    /// <summary>Igual que json.dumps(lista) de Python: separador ", " y solo ASCII.</summary>
    public static string Key(IEnumerable<string> parts) => "[" + string.Join(", ", parts.Select(JsonString)) + "]";

    private static string JsonString(string value)
    {
        var text = new StringBuilder("\"");
        foreach (char c in value)
        {
            switch (c)
            {
                case '"': text.Append("\\\""); break;
                case '\\': text.Append("\\\\"); break;
                case '\n': text.Append("\\n"); break;
                case '\r': text.Append("\\r"); break;
                case '\t': text.Append("\\t"); break;
                case '\b': text.Append("\\b"); break;
                case '\f': text.Append("\\f"); break;
                default:
                    if (c < 0x20 || c > 0x7e) text.Append("\\u").Append(((int)c).ToString("x4"));
                    else text.Append(c);
                    break;
            }
        }
        return text.Append('"').ToString();
    }

    public static List<BootEntry> DemoEntries() =>
    [
        CreateEntry("demo-kubuntu", "Kubuntu GNU/Linux", "Linux"),
        CreateEntry("demo-windows", "Windows Boot Manager", "Windows"),
        CreateEntry("memtest86+", "Memory test (mt86+x64)", "Memtest"),
        CreateEntry("uefi-firmware", "UEFI Firmware Settings", "UEFI"),
    ];
}
