using System.Diagnostics;
using Microsoft.UI.Input;
using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using SelectorGrub.Model;
using Windows.Foundation;
using Windows.Graphics;
using Windows.Storage.Pickers;

namespace SelectorGrub;

public sealed partial class MainWindow : Window
{
    private const string AppTitle = "Selector de arranque GRUB";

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
    private bool sized;

    public MainWindow(LaunchOptions options)
    {
        this.options = options;
        preferences = Preferences.Empty();
        InitializeComponent();

        Title = options.Preview ? $"Vista previa · {AppTitle}" : AppTitle;
        TitleText.Text = Title;
        WindowChrome.Setup(this, AppTitleBar, TitleIcon);
        EditButton.Visibility = options.Preview ? Visibility.Collapsed : Visibility.Visible;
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
        EditButton.SizeChanged += (_, _) => UpdateTitleBarRegions();
    }

    /// <summary>
    /// La barra de título entera sirve para arrastrar la ventana; la zona del lápiz se marca
    /// como «passthrough» para que reciba los clics.
    /// </summary>
    private void UpdateTitleBarRegions()
    {
        var source = InputNonClientPointerSource.GetForWindowId(AppWindow.Id);
        if (EditButton.Visibility != Visibility.Visible || EditButton.XamlRoot is null || EditButton.ActualWidth == 0)
        {
            source.ClearRegionRects(NonClientRegionKind.Passthrough);
            return;
        }
        double scale = EditButton.XamlRoot.RasterizationScale;
        var bounds = EditButton.TransformToVisual(null).TransformBounds(new Rect(0, 0, EditButton.ActualWidth, EditButton.ActualHeight));
        source.SetRegionRects(NonClientRegionKind.Passthrough,
        [
            new RectInt32(
                (int)Math.Round(bounds.X * scale), (int)Math.Round(bounds.Y * scale),
                (int)Math.Round(bounds.Width * scale), (int)Math.Round(bounds.Height * scale)),
        ]);
    }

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
            ShowNotice(InfoBarSeverity.Warning, "No se pudieron leer las preferencias",
                $"{error.Message} Se usarán los títulos e iconos predeterminados.", chooseFolder: false);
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
            ShowNotice(InfoBarSeverity.Error, "No se pudo leer menuentries.txt", error.Message, chooseFolder: !options.Preview);
        }
        if (options.Preview) entries.Add(GrubMenu.CreateEntry("demo-fedora", "Fedora", "Linux"));

        if (folder is null && !options.Preview && !Notice.IsOpen)
        {
            ShowNotice(InfoBarSeverity.Warning, "No encuentro el pendrive del selector",
                "Conéctalo y pulsa Reintentar. Si es la primera vez, arranca Linux, abre el selector y pulsa Activar.",
                chooseFolder: true);
        }
        else if (folder is not null && entries.Count == 0)
        {
            ShowNotice(InfoBarSeverity.Error, "No hay entradas", "menuentries.txt no contiene entradas de arranque válidas.", chooseFolder: true);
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
        EditButton.IsEnabled = groups.Count > 0;
        BuildSelector();
    }

    private string SafeReadChoice(string path)
    {
        try { return Choice.Read(path); }
        catch (Exception) { return ""; }
    }

    private void ShowNotice(InfoBarSeverity severity, string title, string message, bool chooseFolder)
    {
        Notice.Severity = severity;
        Notice.Title = title;
        Notice.Message = message;
        NoticeButtons.Visibility = chooseFolder ? Visibility.Visible : Visibility.Collapsed;
        Notice.Visibility = Visibility.Visible;
        Notice.IsOpen = true;
    }

    private void OnRetry(object sender, RoutedEventArgs e)
    {
        Load();
        FitWindow();
        FocusSelected();
    }

    private async void OnChooseFolder(object sender, RoutedEventArgs e)
    {
        var picker = new FolderPicker { SuggestedStartLocation = PickerLocationId.ComputerFolder };
        picker.FileTypeFilter.Add("*");
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));
        var picked = await picker.PickSingleFolderAsync();
        if (picked is null) return;
        try
        {
            Files.CheckFolder(picked.Path);
        }
        catch (Exception error)
        {
            await ShowMessage("Carpeta no válida", error.Message);
            return;
        }
        ReloadWithFolder(picked.Path);
    }

    private void ReloadWithFolder(string path)
    {
        Notice.IsOpen = false;
        Notice.Visibility = Visibility.Collapsed;
        try
        {
            folder = Files.CheckFolder(path);
            var entries = GrubMenu.ReadEntries(Path.Combine(folder, "menuentries.txt"));
            if (entries.Count == 0) throw new InvalidDataException("menuentries.txt no contiene entradas de arranque válidas.");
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
            ShowNotice(InfoBarSeverity.Error, "No se pudo leer menuentries.txt", error.Message, chooseFolder: true);
        }
        EditButton.IsEnabled = groups.Count > 0;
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
        bool canSave = selected is not null && (folder is not null || options.Preview);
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
        if (selected is null) return;
        if (options.Preview)
        {
            Close();
            return;
        }
        if (folder is null) return;
        try
        {
            Choice.Save(Path.Combine(folder, Choice.FileName), CurrentEntry(selected).Target);
        }
        catch (Exception error)
        {
            await ShowMessage("No se pudo guardar la selección", error.Message);
            return;
        }
        if (restart)
        {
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
                current = CurrentEntry(selected).Target;
                UpdateSummary();
                await ShowMessage("La selección se guardó, pero no se pudo reiniciar", error.Message);
                return;
            }
        }
        Close();
    }

    // ---- Ventana -------------------------------------------------------------

    private void OnEscape(KeyboardAccelerator sender, KeyboardAcceleratorInvokedEventArgs args)
    {
        args.Handled = true;
        Close();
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
            CloseButtonText = "Aceptar",
            XamlRoot = Root.XamlRoot,
        };
        await ShowDialog(dialog);
    }

    private ContentDialog? openDialog;

    /// <summary>WinUI solo permite un ContentDialog abierto a la vez.</summary>
    private async Task<ContentDialogResult> ShowDialog(ContentDialog dialog)
    {
        if (openDialog is not null) return ContentDialogResult.None;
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
        _ = ShowMessage("Error inesperado", error.Message);
    }
}
