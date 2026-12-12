using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Diagnostics;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media.Imaging;
using SelectorGrub.Model;
using Windows.Foundation;
using Windows.Storage.Pickers;

using static SelectorGrub.Localization;

namespace SelectorGrub;

public sealed record LanguageOption(string Code, string Name, BitmapImage? Flag);

public sealed partial class SettingsWindow : Window
{
    private readonly Preferences draft;
    private readonly string preferencesPath;
    private readonly Window owner;
    private readonly bool preview;
    private readonly ObservableCollection<EditorNode> treeRoots = [];
    private readonly Dictionary<string, EditorNode> sections = [];
    private ContentDialog? openDialog;

    /// <summary>Se lanza tras guardar, con las preferencias nuevas.</summary>
    public event Action<Preferences>? Saved;
    public event Action<string?>? SourceRequested;
    public event Action<string>? ThemeChanged;

    public SettingsWindow(Window owner, IReadOnlyList<BootGroup> groups, BootGroup? selected,
        Preferences preferences, string preferencesPath, string? folder, bool preview)
    {
        this.owner = owner;
        this.preview = preview;
        this.preferencesPath = preferencesPath;
        draft = preferences.Clone();
        InitializeComponent();
        Root.Language = Language;
        Title = Tr("settings");
        AutomationProperties.SetName(SettingsTabs, Title);
        BootTab.Text = Tr("boot_options");
        EntriesTab.Text = Tr("edit_entries");
        AppearanceTab.Text = Tr("appearance");
        SourceText.Text = folder ?? Tr("drive_missing");
        RetryButton.Content = Tr("retry");
        ChooseFolderButton.Content = Tr("choose_folder");
        var appearance = AppSettings.Load();
        LanguageOptions.Header = Tr("language");
        var languageOptions = Languages.Select(language => new LanguageOption(
            language.Key, language.Value,
            new BitmapImage(new Uri(Path.Combine(AppContext.BaseDirectory, "Assets", "banderas", language.Key + ".png")))))
            .Prepend(new LanguageOption(AppSettings.System, Tr("follow_system"), null))
            .ToList();
        LanguageOptions.ItemsSource = languageOptions;
        LanguageOptions.SelectedValuePath = nameof(LanguageOption.Code);
        LanguageOptions.SelectedValue = appearance.Language;
        ThemeOptions.Header = Tr("theme");
        ThemeOptions.ItemsSource = new Dictionary<string, string>
        {
            [AppSettings.System] = Tr("follow_system"),
            ["light"] = Tr("theme_light"),
            ["dark"] = Tr("theme_dark"),
        }.ToList();
        ThemeOptions.DisplayMemberPath = "Value";
        ThemeOptions.SelectedValuePath = "Key";
        ThemeOptions.SelectedValue = appearance.Theme;
        AppearanceSaveButton.Content = Tr("save");
        if (preview) SettingsTabs.Items.Remove(BootTab);
        if (groups.Count == 0)
        {
            NoEntriesText.Text = Tr("no_entries");
            NoEntriesText.Visibility = Visibility.Visible;
            EntriesTree.Visibility = Visibility.Collapsed;
            EntriesCommands.Visibility = Visibility.Collapsed;
            EntriesSaveButton.Visibility = Visibility.Collapsed;
        }
        else EntriesPage.Width = 700;
        EntriesSaveButton.Content = Tr("save");
        AutomationProperties.SetName(Tree, Tr("boot_entries"));
        UpButton.Label = Tr("move_up");
        DownButton.Label = Tr("move_down");
        ToolTipService.SetToolTip(UpButton, UpButton.Label);
        ToolTipService.SetToolTip(DownButton, DownButton.Label);
        EditEntryButton.Label = Tr("edit_entry");
        InfoButton.Label = Tr("info");
        WindowChrome.Setup(this, AppTitleBar, TitleIcon);
        WindowChrome.ApplyTheme(this, Root, appearance.Theme);
        Tree.RegisterPropertyChangedCallback(TreeView.SelectedItemProperty, (_, _) => UpdateButtons());
        Tree.ItemInvoked += (_, _) => DispatcherQueue.TryEnqueue(UpdateButtons);

        EditorNode? current = null;
        foreach (string scope in new[] { Preferences.Main, Preferences.Secondary })
        {
            var root = new EditorNode
            {
                Kind = NodeKind.Section,
                Scope = scope,
                Label = scope == Preferences.Main ? Tr("primary") : Tr("secondary"),
            };
            sections[scope] = root;
            treeRoots.Add(root);
            var visible = groups.Where(g => draft.SectionOf(g) == scope).ToList();
            foreach (var group in draft.Sorted(scope, visible, g => g.Key))
            {
                var node = new EditorNode { Kind = NodeKind.Group, Group = group, Entry = group.Entry, Parent = root, IsExpanded = false };
                node.Refresh(draft);
                root.Children.Add(node);
                if (group == selected) current = node;
                if (group.Variants.Count < 2) continue;
                foreach (var variant in draft.Sorted(group.Key, group.Variants, v => v.Key))
                {
                    var child = new EditorNode { Kind = NodeKind.Variant, Group = group, Entry = variant, Parent = node };
                    child.Refresh(draft);
                    node.Children.Add(child);
                }
            }
        }
        Tree.ItemsSource = treeRoots;
        Tree.SelectedItem = current;
        UpdateButtons();

        SettingsTabs.SelectedItem = preview ? EntriesTab : BootTab;
        Root.Loaded += (_, _) =>
        {
            FitCurrentPage(center: true);
            UpdateTabRegion();
        };
        SettingsTabs.SizeChanged += (_, _) => UpdateTabRegion();
        AppTitleBar.SizeChanged += (_, _) => UpdateTabRegion();
        AppWindow.TitleBar.LayoutMetricsChanged += (_, _) => UpdateTabRegion();
    }

    private void OnTabChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs args)
    {
        if (sender.SelectedItem is not { } current) return;
        BootPage.Visibility = current == BootTab ? Visibility.Visible : Visibility.Collapsed;
        EntriesPage.Visibility = current == EntriesTab ? Visibility.Visible : Visibility.Collapsed;
        AppearancePage.Visibility = current == AppearanceTab ? Visibility.Visible : Visibility.Collapsed;
        FitCurrentPage();
    }

    private void FitCurrentPage(bool center = false)
    {
        if (Root.XamlRoot is null || !Root.IsLoaded) return;
        double inset = AppWindow.TitleBar.RightInset / Root.XamlRoot.RasterizationScale;
        SettingsTabs.Measure(new Size(double.PositiveInfinity, AppTitleBar.Height));
        double minWidth = Math.Max(390, SettingsTabs.DesiredSize.Width + inset + 62);
        WindowChrome.Fit(this, Body, AppTitleBar.Height, over: owner, minWidth: minWidth, keepTop: !center);
    }

    private void UpdateTabRegion()
    {
        if (Root.XamlRoot is null) return;
        double inset = AppWindow.TitleBar.RightInset / Root.XamlRoot.RasterizationScale;
        if (AppTitleBar.Padding.Right != inset + 8)
        {
            AppTitleBar.Padding = new Thickness(16, 0, inset + 8, 0);
            DispatcherQueue.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, UpdateTabRegion);
            return;
        }
        WindowChrome.SetInteractiveTitleControl(this, SettingsTabs);
    }

    private async void OnSaveAppearance(object sender, RoutedEventArgs e)
    {
        if (LanguageOptions.SelectedValue is not string language || ThemeOptions.SelectedValue is not string theme) return;
        var appearance = new AppSettings(language, theme);
        try
        {
            appearance.Save();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            await ShowError(Tr("preferences_save_failed"), error.Message);
            return;
        }
        WindowChrome.ApplyTheme(this, Root, theme);
        ThemeChanged?.Invoke(theme);
        if (ResolveLanguage(appearance.Language) == Language)
        {
            Close();
            return;
        }

        try
        {
            string executable = Environment.ProcessPath ?? throw new InvalidOperationException("Process executable unavailable.");
            var start = new ProcessStartInfo(executable);
            var args = Environment.GetCommandLineArgs();
            int firstArgument = Path.GetFileNameWithoutExtension(executable).Equals("dotnet", StringComparison.OrdinalIgnoreCase) ? 0 : 1;
            foreach (string argument in args.Skip(firstArgument)) start.ArgumentList.Add(argument);
            using var restarted = Process.Start(start) ?? throw new InvalidOperationException("Process did not start.");
        }
        catch (Exception error) when (error is Win32Exception or InvalidOperationException)
        {
            await ShowError(Tr("restart_app_failed"), error.Message);
            return;
        }
        Application.Current.Exit();
    }

    private void OnRetrySource(object sender, RoutedEventArgs e)
    {
        SourceRequested?.Invoke(null);
        Close();
    }

    private async void OnChooseFolder(object sender, RoutedEventArgs e)
    {
        var picker = new FolderPicker { SuggestedStartLocation = PickerLocationId.ComputerFolder };
        picker.FileTypeFilter.Add("*");
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WindowChrome.Handle(this));
        var picked = await picker.PickSingleFolderAsync();
        if (picked is null) return;
        try
        {
            Files.CheckFolder(picked.Path);
        }
        catch (Exception error)
        {
            await ShowError(Tr("invalid_folder"), error.Message);
            return;
        }
        SourceRequested?.Invoke(picked.Path);
        Close();
    }

    private EditorNode? SelectedNode => Tree.SelectedItem as EditorNode;

    private void OnEscape(KeyboardAccelerator sender, KeyboardAcceleratorInvokedEventArgs args)
    {
        args.Handled = true;
        Close();
    }

    /// <summary>
    /// Con ItemsSource, el TreeView no siempre lanza SelectionChanged al elegir otro elemento;
    /// por eso también se vigilan SelectedItem y ItemInvoked (en el constructor).
    /// </summary>
    private void OnTreeSelectionChanged(TreeView sender, TreeViewSelectionChangedEventArgs args) => UpdateButtons();

    private void UpdateButtons()
    {
        var node = SelectedNode;
        bool entry = node is { Kind: NodeKind.Group or NodeKind.Variant };
        EditEntryButton.IsEnabled = entry;
        InfoButton.IsEnabled = entry;
        int index = entry ? node!.Parent!.Children.IndexOf(node) : -1;
        UpButton.IsEnabled = entry && index > 0;
        DownButton.IsEnabled = entry && index + 1 < node!.Parent!.Children.Count;
        SectionButton.IsEnabled = node?.Kind == NodeKind.Group;
        SectionButton.Label = node?.Kind == NodeKind.Group
            ? node.Parent!.Scope == Preferences.Main ? Tr("make_secondary") : Tr("make_primary")
            : Tr("change_section");
    }

    private void ShowNode(EditorNode node)
    {
        Tree.SelectedItem = node;
        UpdateButtons();
        DispatcherQueue.TryEnqueue(Microsoft.UI.Dispatching.DispatcherQueuePriority.Low, () =>
        {
            if (Tree.ContainerFromItem(node) is UIElement container) container.StartBringIntoView();
        });
    }

    private void OnMoveUp(object sender, RoutedEventArgs e) => MoveSelected(-1);

    private void OnMoveDown(object sender, RoutedEventArgs e) => MoveSelected(1);

    private void MoveSelected(int direction)
    {
        var node = SelectedNode;
        if (node?.Parent is not { } parent || node.Kind == NodeKind.Section) return;
        int from = parent.Children.IndexOf(node);
        int to = from + direction;
        if (to < 0 || to >= parent.Children.Count) return;
        // Quitar e insertar: el TreeView no siempre refleja un Move de la colección.
        parent.Children.RemoveAt(from);
        parent.Children.Insert(to, node);
        ShowNode(node);
    }

    private void OnChangeSection(object sender, RoutedEventArgs e)
    {
        var node = SelectedNode;
        if (node is not { Kind: NodeKind.Group, Parent: { } from }) return;
        string target = from.Scope == Preferences.Main ? Preferences.Secondary : Preferences.Main;
        var destination = sections[target];
        from.Children.Remove(node);
        node.Parent = destination;
        destination.Children.Add(node);
        destination.IsExpanded = true;
        draft.SetSection(node.Key, from.Scope, target);
        ShowNode(node);
    }

    private async void OnEditEntry(object sender, RoutedEventArgs e)
    {
        var node = SelectedNode;
        if (node is null || node.Kind == NodeKind.Section) return;
        string? icon = draft.IconData(node.Key);

        var title = new TextBox
        {
            Header = Tr("display_title"),
            Text = draft.Title(node.Key) ?? "",
            PlaceholderText = node.Fallback,
        };
        var preview = new Image { Width = 48, Height = 48, Source = Icons.Get(node.Group!.Icon, icon) };
        var change = new Button { Content = Tr("change_icon") };
        var restore = new Button { Content = Tr("restore") };
        ToolTipService.SetToolTip(restore, Tr("restore_hint"));
        var iconRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12 };
        iconRow.Children.Add(new Border
        {
            Width = 64, Height = 64, CornerRadius = new CornerRadius(8), Child = preview,
        });
        var buttons = new StackPanel { Spacing = 8, VerticalAlignment = VerticalAlignment.Center };
        buttons.Children.Add(change);
        buttons.Children.Add(restore);
        iconRow.Children.Add(buttons);
        var body = new StackPanel { Spacing = 16, Width = 340 };
        body.Children.Add(title);
        body.Children.Add(new TextBlock
        {
            Text = $"{Tr("original_title")}: {node.Entry!.Title}",
            TextWrapping = TextWrapping.Wrap,
            Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"],
        });
        body.Children.Add(iconRow);

        change.Click += async (_, _) =>
        {
            var picker = new FileOpenPicker { SuggestedStartLocation = PickerLocationId.PicturesLibrary, ViewMode = PickerViewMode.Thumbnail };
            foreach (string type in new[] { ".png", ".jpg", ".jpeg", ".bmp", ".ico", ".gif", ".tif", ".tiff" })
                picker.FileTypeFilter.Add(type);
            WinRT.Interop.InitializeWithWindow.Initialize(picker, WindowChrome.Handle(this));
            var file = await picker.PickSingleFileAsync();
            if (file is null) return;
            try
            {
                icon = await Icons.EncodeAsync(file);
                preview.Source = Icons.Get(node.Group.Icon, icon);
            }
            catch (Exception error)
            {
                ToolTipService.SetToolTip(change, $"{Tr("image_failed")} {error.Message}");
                change.Content = Tr("image_failed");
            }
        };
        restore.Click += (_, _) =>
        {
            title.Text = "";
            icon = null;
            preview.Source = Icons.Builtin(node.Group.Icon);
        };

        var dialog = new ContentDialog
        {
            Title = Tr("edit_entry"),
            Content = body,
            PrimaryButtonText = Tr("ok"),
            CloseButtonText = Tr("cancel"),
            DefaultButton = ContentDialogButton.Primary,
        };
        dialog.Opened += (_, _) => title.Focus(FocusState.Programmatic);
        if (await ShowDialog(dialog) != ContentDialogResult.Primary) return;
        draft.SetEntry(node.Key, title.Text, icon);
        node.Refresh(draft);
    }

    private async void OnShowInfo(object sender, RoutedEventArgs e)
    {
        var node = SelectedNode;
        if (node is null || node.Kind == NodeKind.Section) return;
        var entry = node.Entry!;
        var rows = new List<(string, string)>
        {
            (Tr("display_title"), draft.Label(node.Key, node.Fallback)),
            (Tr("original_title"), entry.Title),
            (Tr("type"), entry.Type),
            (Tr("grub_id"), entry.Leaf),
        };
        if (entry.Leaf != entry.Id) rows.Add((Tr("grub_path"), entry.Id));
        if (entry.Target != entry.Id) rows.Add((Tr("stored_value"), entry.Target));
        if (entry.Kernel.Length > 0)
        {
            rows.Add((Tr("kernel"), entry.Kernel));
            rows.Add((Tr("mode"), entry.Mode));
        }
        rows.Add((Tr("icon"), draft.IconData(node.Key) is null ? Tr("default") : Tr("custom")));
        if (node.Kind == NodeKind.Group && node.Group!.Variants.Count > 1)
        {
            var variants = draft.Sorted(node.Group.Key, node.Group.Variants, v => v.Key)
                .Select(v => "• " + draft.Label(v.Key, v.Variant)).ToList();
            rows.Add((Tr("variants", variants.Count), string.Join("\n", variants)));
        }

        var list = new StackPanel { Spacing = 12, Width = 420 };
        foreach (var (caption, value) in rows)
        {
            var row = new StackPanel { Spacing = 2 };
            row.Children.Add(new TextBlock
            {
                Text = caption,
                Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"],
            });
            row.Children.Add(new TextBlock { Text = value, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true });
            list.Children.Add(row);
        }
        await ShowDialog(new ContentDialog
        {
            Title = Tr("entry_info"),
            Content = new ScrollViewer { Content = list, MaxHeight = 420, Padding = new Thickness(0, 0, 12, 0) },
            CloseButtonText = Tr("close"),
        });
    }

    private async void OnSave(object sender, RoutedEventArgs e)
    {
        foreach (var (scope, root) in sections)
        {
            draft.SetVisibleOrder(scope, root.Children.Select(n => n.Key).ToList());
            foreach (var group in root.Children.Where(n => n.Children.Count > 0))
                draft.SetVisibleOrder(group.Key, group.Children.Select(n => n.Key).ToList());
        }
        try
        {
            if (!preview) draft.Save(preferencesPath);
        }
        catch (Exception error)
        {
            await ShowError(Tr("preferences_save_failed"), error.Message);
            return;
        }
        Saved?.Invoke(draft.Clone());
        Close();
    }

    private Task<ContentDialogResult> ShowError(string title, string message) => ShowDialog(new ContentDialog
    {
        Title = title,
        Content = new TextBlock { Text = message, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true },
        CloseButtonText = Tr("ok"),
    });

    /// <summary>WinUI solo permite un ContentDialog abierto a la vez en cada ventana.</summary>
    private async Task<ContentDialogResult> ShowDialog(ContentDialog dialog)
    {
        if (openDialog is not null) return ContentDialogResult.None;
        dialog.XamlRoot = Root.XamlRoot;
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
}
