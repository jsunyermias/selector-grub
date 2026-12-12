using System.Diagnostics;
using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Input;
using SelectorGrub.Model;
using Windows.Graphics;

using static SelectorGrub.Localization;

namespace SelectorGrub;

public sealed partial class MainWindow : Window
{
    private readonly LaunchOptions options;
    private string? folder;
    private List<BootGroup> groups = [];
    private Preferences preferences;
    private string current = "";
    private readonly Dictionary<string, BootEntry> chosen = new(StringComparer.Ordinal);
    private BootGroup? selected;
    private List<Tile> mainTiles = [];
    private List<Tile> secondaryTiles = [];
    private bool syncingSelection;
    private bool restartInProgress;
    private bool sized;

    public MainWindow(LaunchOptions options)
    {
        this.options = options;
        preferences = Preferences.Empty();
        InitializeComponent();

        string title = Tr("app_title");
        Title = options.Preview ? Tr("preview", title) : title;
        Root.Language = Language;
        SaveText.Text = Tr("save");
        RestartText.Text = Tr("save_restart");
        RetryButton.Content = Tr("retry");
        NoticeSettingsButton.Content = Tr("settings");
        AutomationProperties.SetName(MainList, Tr("boot_options"));
        AutomationProperties.SetName(SecondaryList, Tr("secondary_options"));
        AutomationProperties.SetName(SettingsButton, Tr("settings"));
        ToolTipService.SetToolTip(SettingsButton, Tr("settings"));
        TitleText.Text = Title;
        WindowChrome.Setup(this, AppTitleBar, TitleIcon);
        WindowChrome.ApplyTheme(this, Root, AppSettings.Load().Theme);
        AppWindow.Resize(new SizeInt32(720, 520));

        Load();
        StartCapture();
        Root.Loaded += (_, _) =>
        {
            sized = true;
            FitWindow();
            FocusSelected();
        };
        AppTitleBar.SizeChanged += (_, _) => UpdateTitleBarRegions();
        AppTitleBar.Loaded += (_, _) => UpdateTitleBarRegions();
        SettingsButton.SizeChanged += (_, _) => UpdateTitleBarRegions();
    }

    /// <summary>
    /// El botón de ajustes recibe clics dentro de la barra de título.
    /// </summary>
    private void UpdateTitleBarRegions() => WindowChrome.SetInteractiveTitleControl(this, SettingsButton);

    /// <summary>Solo existe en la compilación de prueba CAPTURA.</summary>
    partial void StartCapture();

    // ---- Carga ---------------------------------------------------------------

    private void Load()
    {
        Notice.IsOpen = false;
        Notice.Visibility = Visibility.Collapsed;
        try
        {
            preferences = Preferences.Load(options.PreferencesPath);
        }
        catch (Exception error)
        {
            preferences = Preferences.Empty();
            ShowNotice(InfoBarSeverity.Warning, Tr("preferences_read_failed"),
                $"{error.Message} {Tr("preferences_defaults")}", showActions: false);
        }

        List<BootEntry> entries = [];
        try
        {
            folder = options.Folder is { Length: > 0 } explicitFolder ? Files.CheckFolder(explicitFolder) : Files.FindChoiceFolder();
            if (folder is not null) entries = GrubMenu.ReadEntries(Path.Combine(folder, "menuentries.txt"));
            else if (options.Preview) entries = GrubMenu.DemoEntries();
        }
        catch (Exception error)
        {
            folder = null;
            ShowNotice(InfoBarSeverity.Error, Tr("menu_read_failed"), error.Message, showActions: !options.Preview);
        }
        if (options.Preview) entries.Add(GrubMenu.CreateEntry("demo-fedora", "Fedora", "Linux"));

        if (folder is null && !options.Preview && !Notice.IsOpen)
        {
            ShowNotice(InfoBarSeverity.Warning, Tr("drive_missing"),
                Tr("drive_retry"),
                showActions: true);
        }
        else if (folder is not null && entries.Count == 0)
        {
            ShowNotice(InfoBarSeverity.Error, Tr("no_entries"), Tr("invalid_menu"), showActions: true);
        }

        groups = GrubMenu.GroupEntries(entries);
        current = folder is null ? "" : SafeReadChoice(Path.Combine(folder, Choice.FileName));
        chosen.Clear();
        selected = groups.FirstOrDefault();
        foreach (var group in groups)
        {
            var match = group.Variants.FirstOrDefault(v => v.Target == current || v.Id == current);
            if (match is not null)
            {
                selected = group;
                chosen[group.Key] = match;
                break;
            }
        }
        BuildSelector();
    }

    private string SafeReadChoice(string path)
    {
        try { return Choice.Read(path); }
        catch (Exception) { return ""; }
    }

    private void ShowNotice(InfoBarSeverity severity, string title, string message, bool showActions)
    {
        Notice.Severity = severity;
        Notice.Title = title;
        Notice.Message = message;
        NoticeButtons.Visibility = showActions ? Visibility.Visible : Visibility.Collapsed;
        Notice.Visibility = Visibility.Visible;
        Notice.IsOpen = true;
    }

    private void OnRetry(object sender, RoutedEventArgs e)
    {
        Load();
        FitWindow();
        FocusSelected();
    }

    private void ReloadWithFolder(string path)
    {
        Notice.IsOpen = false;
        Notice.Visibility = Visibility.Collapsed;
        try
        {
            folder = Files.CheckFolder(path);
            var entries = GrubMenu.ReadEntries(Path.Combine(folder, "menuentries.txt"));
            if (entries.Count == 0) throw new InvalidDataException(Tr("invalid_menu"));
            groups = GrubMenu.GroupEntries(entries);
            current = SafeReadChoice(Path.Combine(folder, Choice.FileName));
            chosen.Clear();
            selected = groups.FirstOrDefault();
            foreach (var group in groups)
            {
                var match = group.Variants.FirstOrDefault(v => v.Target == current || v.Id == current);
                if (match is null) continue;
                selected = group;
                chosen[group.Key] = match;
                break;
            }
        }
        catch (Exception error)
        {
            folder = null;
            groups = [];
            ShowNotice(InfoBarSeverity.Error, Tr("menu_read_failed"), error.Message, showActions: true);
        }
        BuildSelector();
        FitWindow();
        FocusSelected();
    }

    // ---- Selector ------------------------------------------------------------

    private BootEntry CurrentEntry(BootGroup group) =>
        chosen.TryGetValue(group.Key, out var entry) ? entry : group.Variants[0];

    private Tile MakeTile(BootGroup group)
    {
        var tile = new Tile(group);
        RefreshTile(tile);
        return tile;
    }

    private void RefreshTile(Tile tile)
    {
        var group = tile.Group;
        tile.Label = preferences.Label(group.Key, group.Label);
        tile.Icon = Icons.Get(group.Icon, preferences.IconData(group.Key));
        var entry = CurrentEntry(group);
        tile.Subtitle = group.Variants.Count > 1 ? preferences.Label(entry.Key, entry.Variant) : "";
    }

    private void BuildSelector()
    {
        var main = groups.Where(g => preferences.SectionOf(g) == Preferences.Main).ToList();
        var secondary = groups.Where(g => preferences.SectionOf(g) == Preferences.Secondary).ToList();
        mainTiles = preferences.Sorted(Preferences.Main, main, g => g.Key).Select(MakeTile).ToList();
        secondaryTiles = preferences.Sorted(Preferences.Secondary, secondary, g => g.Key).Select(MakeTile).ToList();

        // Rejilla casi cuadrada, como en Kubuntu: filas = ⌊√n⌋.
        int rows = (int)Math.Floor(Math.Sqrt(mainTiles.Count));
        int columns = rows > 0 ? (int)Math.Ceiling(mainTiles.Count / (double)rows) : 0;
        double tileWidth = 164 + 12;
        double width = Math.Max(1, columns) * tileWidth;
        var area = DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Nearest).WorkArea;
        double scale = Root.XamlRoot?.RasterizationScale ?? 1.0;
        width = Math.Min(width, area.Width / scale - 64);

        syncingSelection = true;
        MainList.Width = width + 4;
        MainList.ItemsSource = mainTiles;
        MainList.Visibility = mainTiles.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
        SecondaryList.MaxWidth = Math.Max(width + 4, 520 - 48); // ancho mínimo de la ventana menos márgenes
        SecondaryList.ItemsSource = secondaryTiles;
        SecondaryList.Visibility = secondaryTiles.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
        MainList.SelectedItem = mainTiles.FirstOrDefault(t => t.Group == selected);
        SecondaryList.SelectedItem = secondaryTiles.FirstOrDefault(t => t.Group == selected);
        syncingSelection = false;

        MarkSelected();
        UpdateSummary();
    }

    private void MarkSelected()
    {
        foreach (var tile in mainTiles.Concat(secondaryTiles)) tile.IsSelected = tile.Group == selected;
    }

    private void UpdateSummary()
    {
        bool canSave = !restartInProgress && selected is not null && (folder is not null || options.Preview);
        SaveButton.IsEnabled = canSave;
        RestartButton.IsEnabled = canSave;
    }

    private void OnTileSelected(object sender, SelectionChangedEventArgs e)
    {
        if (syncingSelection) return;
        if (sender is not GridView list || list.SelectedItem is not Tile tile) return;
        syncingSelection = true;
        if (list == MainList) SecondaryList.SelectedItem = null; else MainList.SelectedItem = null;
        syncingSelection = false;
        selected = tile.Group;
        MarkSelected();
        UpdateSummary();
    }

    private void OnTileClick(object sender, ItemClickEventArgs e)
    {
        if (sender is GridView list && e.ClickedItem is Tile tile) ShowVariants(list, tile);
    }

    private void ShowVariants(GridView list, Tile tile)
    {
        list.SelectedItem = tile;
        if (tile.Group.Variants.Count < 2) return;
        if (list.ContainerFromItem(tile) is not FrameworkElement container) return;

        var menu = new MenuFlyout { Placement = Microsoft.UI.Xaml.Controls.Primitives.FlyoutPlacementMode.Bottom };
        var currentEntry = CurrentEntry(tile.Group);
        foreach (var variant in preferences.Sorted(tile.Group.Key, tile.Group.Variants, v => v.Key))
        {
            var item = new RadioMenuFlyoutItem
            {
                Text = preferences.Label(variant.Key, variant.Variant),
                GroupName = "variantes",
                IsChecked = variant.Key == currentEntry.Key,
            };
            if (preferences.IconData(variant.Key) is { } data && Icons.Get("", data) is { } source)
                item.Icon = new ImageIcon { Source = source };
            item.Click += (_, _) =>
            {
                chosen[tile.Group.Key] = variant;
                selected = tile.Group;
                RefreshTile(tile);
                MarkSelected();
                UpdateSummary();
            };
            menu.Items.Add(item);
        }
        menu.ShowAt(container);
    }

    private void FocusSelected()
    {
        foreach (var list in new[] { MainList, SecondaryList })
        {
            if (list.SelectedItem is not null && list.ContainerFromItem(list.SelectedItem) is Control control)
            {
                control.Focus(FocusState.Programmatic);
                return;
            }
        }
    }

    private async void OnSave(object sender, RoutedEventArgs e) => await SaveSelection(restart: false);

    private async void OnSaveAndRestart(object sender, RoutedEventArgs e) => await SaveSelection(restart: true);

    private async Task SaveSelection(bool restart)
    {
        if (selected is null || restartInProgress || (!options.Preview && folder is null)) return;
        string target = CurrentEntry(selected).Target;
        if (restart)
        {
            var confirmation = new ContentDialog
            {
                Title = Tr("save_restart"),
                Content = new TextBlock { Text = Tr("confirm_restart"), TextWrapping = TextWrapping.Wrap },
                PrimaryButtonText = Tr("save_restart"),
                CloseButtonText = Tr("cancel"),
                DefaultButton = ContentDialogButton.Close,
                XamlRoot = Root.XamlRoot,
            };
            if (await ShowDialog(confirmation) != ContentDialogResult.Primary) return;
        }
        if (options.Preview)
        {
            Close();
            return;
        }
        if (folder is null) return;
        try
        {
            Choice.Save(Path.Combine(folder, Choice.FileName), target);
        }
        catch (Exception error)
        {
            await ShowMessage(Tr("save_failed"), error.Message);
            return;
        }
        if (restart)
        {
            restartInProgress = true;
            UpdateSummary();
            try
            {
                var start = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "shutdown.exe"), "/r /t 0")
                {
                    CreateNoWindow = true,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                };
                using var process = Process.Start(start)!;
                string output = (await process.StandardError.ReadToEndAsync()) + (await process.StandardOutput.ReadToEndAsync());
                await process.WaitForExitAsync();
                if (process.ExitCode != 0) throw new InvalidOperationException(output.Trim());
            }
            catch (Exception error)
            {
                current = target;
                restartInProgress = false;
                UpdateSummary();
                await ShowMessage(Tr("restart_failed"), error.Message);
                return;
            }
        }
        Close();
    }

    // ---- Ventana -------------------------------------------------------------

    private void OnEscape(KeyboardAccelerator sender, KeyboardAcceleratorInvokedEventArgs args)
    {
        args.Handled = true;
        if (openDialog is { } dialog) dialog.Hide();
        else Close();
    }

    /// <summary>Ajusta la ventana a su contenido y la centra en la pantalla.</summary>
    private void FitWindow()
    {
        if (sized) WindowChrome.Fit(this, SelectorView, AppTitleBar.Height, minWidth: 520);
    }

    private async Task ShowMessage(string title, string message)
    {
        var dialog = new ContentDialog
        {
            Title = title,
            Content = new TextBlock { Text = message, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true },
            CloseButtonText = Tr("ok"),
            XamlRoot = Root.XamlRoot,
        };
        await ShowDialog(dialog);
    }

    private ContentDialog? openDialog;

    /// <summary>WinUI solo permite un ContentDialog abierto a la vez.</summary>
    private async Task<ContentDialogResult> ShowDialog(ContentDialog dialog)
    {
        if (openDialog is not null) return ContentDialogResult.None;
        dialog.RequestedTheme = Root.ActualTheme;
        openDialog = dialog;
        try
        {
            return await dialog.ShowAsync();
        }
        finally
        {
            openDialog = null;
        }
    }

    /// <summary>Para errores no previstos: se muestran en vez de cerrar la aplicación.</summary>
    public void ReportUnexpected(Exception error)
    {
        if (Root.XamlRoot is null || openDialog is not null) return;
        _ = ShowMessage(Tr("unexpected_error"), error.Message);
    }
}
