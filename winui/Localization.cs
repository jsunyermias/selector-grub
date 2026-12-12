using System.Text.Json;
using Windows.System.UserProfile;

namespace SelectorGrub;

internal static class Localization
{
    private const string DefaultLanguage = "en";
    private static readonly Dictionary<string, string> English = ReadCatalog(DefaultLanguage);
    public static IReadOnlyDictionary<string, string> Languages { get; } = ReadCatalog("languages");

    public static string Language { get; } = ResolveLanguage(AppSettings.Load().Language);
    private static readonly Dictionary<string, string> Messages = Language == DefaultLanguage
        ? English : ReadCatalog(Language);

    private static Dictionary<string, string> ReadCatalog(string name)
    {
        using var stream = typeof(Localization).Assembly.GetManifestResourceStream($"locales.{name}.json")
            ?? throw new InvalidOperationException($"Missing message catalog: {name}");
        return JsonSerializer.Deserialize<Dictionary<string, string>>(stream)!;
    }

    public static string ResolveLanguage(string preference)
    {
        if (Languages.ContainsKey(preference)) return preference;
        foreach (string tag in GlobalizationPreferences.Languages)
        {
            string code = tag.Replace('_', '-');
            string primary = code.Split('-', 2)[0];
            string? match = Languages.Keys.FirstOrDefault(candidate =>
                string.Equals(candidate, code, StringComparison.OrdinalIgnoreCase));
            match ??= Languages.Keys.FirstOrDefault(candidate =>
                string.Equals(candidate.Split('-', 2)[0], primary, StringComparison.OrdinalIgnoreCase));
            if (match is not null) return match;
        }
        return DefaultLanguage;
    }

    public static string Tr(string key, params object[] arguments) =>
        string.Format(Messages.GetValueOrDefault(key) ?? English[key], arguments);
}
