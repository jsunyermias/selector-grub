using System.Text.Json;

namespace SelectorGrub;

internal sealed record AppSettings(string Language = "system", string Theme = "system")
{
    public const string System = "system";
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private static string SettingsPath =>
        Path.Combine(Path.GetDirectoryName(LaunchOptions.DefaultPreferences)!, "settings.json");

    public static AppSettings Load()
    {
        try
        {
            var saved = JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(SettingsPath), JsonOptions);
            if (saved is not null)
            {
                return new AppSettings(
                    saved.Language is { } code && Localization.Languages.ContainsKey(code) ? code : System,
                    saved.Theme is "light" or "dark" ? saved.Theme : System);
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException) { }

        // Older versions stored only the language in a separate file.
        try
        {
            string code = File.ReadAllText(Path.Combine(Path.GetDirectoryName(SettingsPath)!, "language")).Trim();
            if (Localization.Languages.ContainsKey(code)) return new AppSettings(code);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        return new AppSettings();
    }

    public void Save()
    {
        string path = SettingsPath;
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        string temporary = path + "." + Guid.NewGuid().ToString("N");
        try
        {
            File.WriteAllText(temporary, JsonSerializer.Serialize(this, JsonOptions) + "\n");
            File.Move(temporary, path, overwrite: true);
        }
        finally
        {
            File.Delete(temporary);
        }
    }
}
