using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;

using static SelectorGrub.Localization;

namespace SelectorGrub.Model;

/// <summary>
/// entradas.json, con el mismo formato que en Kubuntu:
/// { "entries": { clave: { "title", "icon" (PNG en base64), "section" } }, "order": { ámbito: [claves] } }.
/// Los campos desconocidos se conservan al guardar.
/// </summary>
public sealed class Preferences
{
    public const string Main = "main";
    public const string Secondary = "secondary";

    private readonly JsonObject root;

    private Preferences(JsonObject root)
    {
        this.root = root;
        if (root["entries"] is not JsonObject) root["entries"] = new JsonObject();
        if (root["order"] is not JsonObject) root["order"] = new JsonObject();
    }

    private JsonObject Entries => (JsonObject)root["entries"]!;
    private JsonObject Order => (JsonObject)root["order"]!;

    public static Preferences Load(string path)
    {
        if (!File.Exists(path)) return new Preferences(new JsonObject());
        var node = JsonNode.Parse(File.ReadAllText(path, GrubMenu.Utf8));
        if (node is not JsonObject obj) throw new InvalidDataException(Tr("preferences_invalid", path));
        return new Preferences(obj);
    }

    public static Preferences Empty() => new(new JsonObject());

    public Preferences Clone() => new((JsonObject)root.DeepClone());

    public void Save(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        string json = root.ToJsonString(new JsonSerializerOptions
        {
            WriteIndented = true,
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        });
        Files.WriteAtomically(path, json + "\n");
    }

    private static string? Text(JsonNode? node) =>
        node is JsonValue value && value.TryGetValue<string>(out var text) ? text : null;

    private JsonObject? Entry(string key) => Entries[key] as JsonObject;

    public string? Title(string key)
    {
        string? title = Text(Entry(key)?["title"]);
        return string.IsNullOrWhiteSpace(title) ? null : title;
    }

    public string? IconData(string key)
    {
        string? icon = Text(Entry(key)?["icon"]);
        return string.IsNullOrEmpty(icon) ? null : icon;
    }

    public string Label(string key, string fallback) => Title(key) ?? fallback;

    public string SectionOf(BootGroup group)
    {
        string? section = Text(Entry(group.Key)?["section"]);
        return section is Main or Secondary ? section : group.DefaultSection;
    }

    /// <summary>Cambia título e icono; la sección se mantiene.</summary>
    public void SetEntry(string key, string? title, string? icon)
    {
        var updated = new JsonObject();
        string? section = Text(Entry(key)?["section"]);
        if (!string.IsNullOrEmpty(section)) updated["section"] = section;
        if (!string.IsNullOrWhiteSpace(title)) updated["title"] = title.Trim();
        if (!string.IsNullOrEmpty(icon)) updated["icon"] = icon;
        Entries[key] = updated;
    }

    public void SetSection(string key, string from, string to)
    {
        if (Entry(key) is not JsonObject entry)
        {
            entry = new JsonObject();
            Entries[key] = entry;
        }
        entry["section"] = to;
        SetOrder(from, GetOrder(from).Where(k => k != key));
    }

    public List<string> GetOrder(string scope) =>
        Order[scope] is JsonArray array ? array.Select(Text).OfType<string>().ToList() : [];

    private void SetOrder(string scope, IEnumerable<string> keys) =>
        Order[scope] = new JsonArray(keys.Select(k => (JsonNode?)JsonValue.Create(k)).ToArray());

    /// <summary>Ordena los elementos visibles; los que no estén en la lista van al final, en su orden original.</summary>
    public List<T> Sorted<T>(string scope, IReadOnlyList<T> items, Func<T, string> key)
    {
        var positions = new Dictionary<string, int>(StringComparer.Ordinal);
        var order = GetOrder(scope);
        for (int i = 0; i < order.Count; i++) positions[order[i]] = i;
        return items
            .Select((item, index) => (item, index))
            .OrderBy(x => positions.TryGetValue(key(x.item), out int p) ? p : positions.Count + x.index)
            .Select(x => x.item)
            .ToList();
    }

    /// <summary>Solo se reordenan los visibles: los que desaparezcan siguen en las preferencias.</summary>
    public void SetVisibleOrder(string scope, IReadOnlyList<string> visible)
    {
        var set = new HashSet<string>(visible, StringComparer.Ordinal);
        int next = 0;
        var result = new List<string>();
        foreach (string key in GetOrder(scope))
        {
            if (!set.Contains(key)) result.Add(key);
            else if (next < visible.Count) result.Add(visible[next++]);
        }
        while (next < visible.Count) result.Add(visible[next++]);
        SetOrder(scope, result);
    }
}
