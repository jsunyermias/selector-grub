using System.Collections.ObjectModel;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using SelectorGrub.Model;
using Windows.Storage.Pickers;

namespace SelectorGrub;

/// <summary>
/// Ventana «Personalizar entradas»: títulos, iconos, orden y secciones.
/// Trabaja sobre una copia de las preferencias y solo las escribe al pulsar Guardar.
/// </summary>
public sealed partial class EditorWindow : Window
{
    private readonly Preferences draft;
    private readonly string preferencesPath;
    private readonly Window owner;
    private readonly ObservableCollection<EditorNode> treeRoots = [];
    private readonly Dictionary<string, EditorNode> sections = [];
    private ContentDialog? openDialog;

    /// <summary>Se lanza tras guardar, con las preferencias nuevas.</summary>
    public event Action<Preferences>? Saved;

    public EditorWindow(Window owner, IReadOnlyList<BootGroup> groups, BootGroup? selected, Preferences preferences, string preferencesPath)
    {
        this.owner = owner;
        this.preferencesPath = preferencesPath;
        draft = preferences.Clone();
        InitializeComponent();
        WindowChrome.Setup(this, AppTitleBar, TitleIcon);
        Tree.RegisterPropertyChangedCallback(TreeView.SelectedItemProperty, (_, _) => UpdateButtons());
        Tree.ItemInvoked += (_, _) => DispatcherQueue.TryEnqueue(UpdateButtons);

        EditorNode? current = null;
        foreach (string scope in new[] { Preferences.Main, Preferences.Secondary })
        {
            var root = new EditorNode
            {
                Kind = NodeKind.Section,
                Scope = scope,
                Label = scope == Preferences.Main ? "Principales" : "Secundarias",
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

        Root.Loaded += (_, _) =>
        {
            WindowChrome.Fit(this, Body, AppTitleBar.Height, over: owner);
            Tree.Focus(FocusState.Programmatic);
        };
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
            ? node.Parent!.Scope == Preferences.Main ? "Hacer secundaria" : "Hacer principal"
            : "Cambiar de sección";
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
            Header = "Título en el selector",
            Text = draft.Title(node.Key) ?? "",
            PlaceholderText = node.Fallback,
        };
        var preview = new Image { Width = 48, Height = 48, Source = Icons.Get(node.Group!.Icon, icon) };
        var change = new Button { Content = "Cambiar icono…" };
        var restore = new Button { Content = "Restaurar" };
        ToolTipService.SetToolTip(restore, "Vuelve al título y al icono originales");
        var iconRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12 };
        iconRow.Children.Add(new Border
        {
            Width = 64, Height = 64, CornerRadius = new CornerRadius(8), Child = preview,
            Background = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources["CardBackgroundFillColorSecondaryBrush"],
        });
        var buttons = new StackPanel { Spacing = 8, VerticalAlignment = VerticalAlignment.Center };
        buttons.Children.Add(change);
        buttons.Children.Add(restore);
        iconRow.Children.Add(buttons);
        var body = new StackPanel { Spacing = 16, Width = 340 };
        body.Children.Add(title);
        body.Children.Add(new TextBlock
        {
            Text = $"Nombre original en GRUB: {node.Entry!.Title}",
            TextWrapping = TextWrapping.Wrap,
            Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"],
            Foreground = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources["TextFillColorSecondaryBrush"],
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
                ToolTipService.SetToolTip(change, $"No se pudo abrir la imagen: {error.Message}");
                change.Content = "No se pudo abrir la imagen";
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
            Title = "Editar entrada",
            Content = body,
            PrimaryButtonText = "Aceptar",
            CloseButtonText = "Cancelar",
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
            ("Título en el selector", draft.Label(node.Key, node.Fallback)),
            ("Nombre original en GRUB", entry.Title),
            ("Tipo", entry.Type),
            ("Identificador en GRUB", entry.Leaf),
        };
        if (entry.Leaf != entry.Id) rows.Add(("Ruta completa en GRUB", entry.Id));
        if (entry.Target != entry.Id) rows.Add(("Valor que se guarda", entry.Target));
        if (entry.Kernel.Length > 0)
        {
            rows.Add(("Kernel", entry.Kernel));
            rows.Add(("Modo", entry.Mode));
        }
        rows.Add(("Icono", draft.IconData(node.Key) is null ? "Predeterminado" : "Personalizado"));
        if (node.Kind == NodeKind.Group && node.Group!.Variants.Count > 1)
        {
            var variants = draft.Sorted(node.Group.Key, node.Group.Variants, v => v.Key)
                .Select(v => "• " + draft.Label(v.Key, v.Variant)).ToList();
            rows.Add(($"Variantes ({variants.Count})", string.Join("\n", variants)));
        }

        var list = new StackPanel { Spacing = 12, Width = 420 };
        foreach (var (caption, value) in rows)
        {
            var row = new StackPanel { Spacing = 2 };
            row.Children.Add(new TextBlock
            {
                Text = caption,
                Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"],
                Foreground = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources["TextFillColorSecondaryBrush"],
            });
            row.Children.Add(new TextBlock { Text = value, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true });
            list.Children.Add(row);
        }
        await ShowDialog(new ContentDialog
        {
            Title = "Información de la entrada",
            Content = new ScrollViewer { Content = list, MaxHeight = 420, Padding = new Thickness(0, 0, 12, 0) },
            CloseButtonText = "Cerrar",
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
            draft.Save(preferencesPath);
        }
        catch (Exception error)
        {
            await ShowDialog(new ContentDialog
            {
                Title = "No se pudieron guardar las preferencias",
                Content = new TextBlock { Text = error.Message, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true },
                CloseButtonText = "Aceptar",
            });
            return;
        }
        Saved?.Invoke(draft);
        Close();
    }

    /// <summary>WinUI solo permite un ContentDialog abierto a la vez en cada ventana.</summary>
    private async Task<ContentDialogResult> ShowDialog(ContentDialog dialog)
    {
        if (openDialog is not null) return ContentDialogResult.None;
        dialog.XamlRoot = Root.XamlRoot;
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
