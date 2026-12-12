#if CAPTURA
using System.Runtime.InteropServices.WindowsRuntime;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Imaging;
using SelectorGrub.Model;
using Windows.Graphics.Imaging;

namespace SelectorGrub;

/// <summary>
/// Solo en la compilación de prueba (-p:DefineConstants=CAPTURA): recorre la app, dibuja cada
/// ventana a PNG en la carpeta de SELECTORGRUB_CAPTURA y se cierra. La app normal no incluye este código.
/// </summary>
public sealed partial class MainWindow
{
    partial void StartCapture()
    {
        string? folder = Environment.GetEnvironmentVariable("SELECTORGRUB_CAPTURA");
        if (string.IsNullOrEmpty(folder)) return;
        Root.Background = (Brush)Application.Current.Resources["SolidBackgroundFillColorBaseBrush"];
        Root.Loaded += async (_, _) =>
        {
            try
            {
                await Task.Delay(1500);
                await Capture.Save(Root, Path.Combine(folder, "1-selector.png"));

                var kubuntu = mainTiles.First(t => t.Group.Variants.Count > 1);
                ShowVariants(MainList, kubuntu);
                await Task.Delay(800);
                await Capture.SavePopups(Root, Path.Combine(folder, "2-variantes.png"));
                Capture.ClosePopups(Root);

                OnOpenSettings(this, new RoutedEventArgs());
                var window = settings!;
                var closed = new TaskCompletionSource();
                window.Closed += (_, _) => closed.TrySetResult();
                await window.RunCaptureAsync(folder, kubuntu.Group);
                await closed.Task;
                await Task.Delay(1200);
                File.WriteAllText(Path.Combine(folder, "ventanas.txt"),
                    $"principal activa tras cerrar el editor: {Root.XamlRoot is not null}\n");
                await Capture.Save(Root, Path.Combine(folder, "7-selector-guardado.png"));
            }
            catch (Exception error)
            {
                File.WriteAllText(Path.Combine(folder, "error.txt"), error.ToString());
            }
            Application.Current.Exit();
        };
    }
}

public sealed partial class SettingsWindow
{
    public async Task RunCaptureAsync(string folder, BootGroup kubuntu)
    {
        Root.Background = (Brush)Application.Current.Resources["SolidBackgroundFillColorBaseBrush"];
        SettingsTabs.SelectedItem = EntriesTab;
        await Task.Delay(1200);
        File.WriteAllText(Path.Combine(folder, "editor-ventana.txt"),
            $"tamaño={AppWindow.Size.Width}x{AppWindow.Size.Height} posición={AppWindow.Position.X},{AppWindow.Position.Y}\n" +
            $"principal={owner.AppWindow.Size.Width}x{owner.AppWindow.Size.Height} posición={owner.AppWindow.Position.X},{owner.AppWindow.Position.Y}\n");

        var node = treeRoots[0].Children.First(n => n.Group == kubuntu);
        node.IsExpanded = true;
        Tree.SelectedItem = node;
        await Task.Delay(800);
        await Capture.Save(Root, Path.Combine(folder, "3-editor.png"));

        OnShowInfo(this, new RoutedEventArgs());
        await Task.Delay(800);
        await Capture.SavePopups(Root, Path.Combine(folder, "4-info.png"));
        openDialog?.Hide();
        await Task.Delay(500);

        OnEditEntry(this, new RoutedEventArgs());
        await Task.Delay(800);
        await Capture.SavePopups(Root, Path.Combine(folder, "5-editar.png"));
        openDialog?.Hide();
        await Task.Delay(500);

        MoveSelected(1);
        Tree.SelectedItem = treeRoots[0].Children.First(n => n.Group!.Icon == "windows");
        OnChangeSection(this, new RoutedEventArgs());
        await Task.Delay(600);
        await Capture.Save(Root, Path.Combine(folder, "6-editor-cambios.png"));
        OnSave(this, new RoutedEventArgs());
    }
}

internal static class Capture
{
    public static async Task SavePopups(FrameworkElement root, string path)
    {
        int i = 0;
        foreach (var popup in VisualTreeHelper.GetOpenPopupsForXamlRoot(root.XamlRoot))
        {
            if (popup.Child is UIElement child)
                await Save(root, i++ == 0 ? path : path.Replace(".png", $"-{i}.png"), child);
        }
        if (i == 0) File.WriteAllText(path + ".txt", "sin ventanas emergentes abiertas");
    }

    public static void ClosePopups(FrameworkElement root)
    {
        foreach (var popup in VisualTreeHelper.GetOpenPopupsForXamlRoot(root.XamlRoot)) popup.IsOpen = false;
    }

    public static async Task Save(FrameworkElement root, string path, UIElement? element = null)
    {
        var bitmap = new RenderTargetBitmap();
        await bitmap.RenderAsync(element ?? root);
        var pixels = await bitmap.GetPixelsAsync();
        using var stream = File.Create(path).AsRandomAccessStream();
        var encoder = await BitmapEncoder.CreateAsync(BitmapEncoder.PngEncoderId, stream);
        double dpi = 96 * root.XamlRoot.RasterizationScale;
        encoder.SetPixelData(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Premultiplied,
            (uint)bitmap.PixelWidth, (uint)bitmap.PixelHeight, dpi, dpi, pixels.ToArray());
        await encoder.FlushAsync();
    }
}
#endif
