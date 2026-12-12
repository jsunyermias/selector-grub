using Microsoft.UI.Xaml;

namespace SelectorGrub;

public sealed partial class MainWindow
{
    private SettingsWindow? settings;

    private void OnOpenSettings(object sender, RoutedEventArgs e)
    {
        if (settings is not null)
        {
            settings.Activate();
            return;
        }
        settings = new SettingsWindow(this, groups, selected, preferences, options.PreferencesPath, folder, options.Preview);
        settings.Saved += saved =>
        {
            preferences = saved;
            BuildSelector();
            FitWindow();
        };
        settings.ThemeChanged += theme => WindowChrome.ApplyTheme(this, Root, theme);
        settings.SourceRequested += path =>
        {
            if (path is null) OnRetry(this, new RoutedEventArgs());
            else ReloadWithFolder(path);
        };
        WindowChrome.ShowModal(settings, this, closed: () =>
        {
            settings = null;
            FocusSelected();
        });
    }
}
