using Microsoft.UI.Xaml;

namespace SelectorGrub;

public partial class App : Application
{
    private Window? window;

    public App()
    {
        InitializeComponent();
        UnhandledException += (_, e) =>
        {
            if (window is MainWindow main)
            {
                e.Handled = true;
                main.ReportUnexpected(e.Exception);
            }
        };
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        var options = LaunchOptions.Parse(Environment.GetCommandLineArgs().Skip(1).ToArray());
        window = new MainWindow(options);
        window.Activate();
    }
}

/// <summary>Mismos argumentos que la versión en PowerShell: -Carpeta, -Preferencias y -VistaPrevia.</summary>
public sealed record LaunchOptions(string? Folder, string PreferencesPath, bool Preview)
{
    public static string DefaultPreferences =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SelectorGRUB", "entradas.json");

    public static LaunchOptions Parse(string[] args)
    {
        string? folder = null;
        string preferences = DefaultPreferences;
        bool preview = false;
        for (int i = 0; i < args.Length; i++)
        {
            string name = args[i].TrimStart('-', '/').ToLowerInvariant();
            string? Next() => i + 1 < args.Length ? args[++i] : null;
            switch (name)
            {
                case "carpeta":
                case "folder":
                    folder = Next();
                    break;
                case "preferencias":
                case "preferences":
                    preferences = Next() ?? preferences;
                    break;
                case "vistaprevia":
                case "vista-previa":
                case "preview":
                    preview = true;
                    break;
            }
        }
        return new LaunchOptions(folder, Path.GetFullPath(preferences), preview);
    }
}
