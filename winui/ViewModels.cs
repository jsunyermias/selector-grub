using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Imaging;
using SelectorGrub.Model;
using Windows.Graphics.Imaging;
using Windows.Storage;
using Windows.Storage.Streams;

namespace SelectorGrub;

public abstract class Observable : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler? PropertyChanged;

    protected void Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return;
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
    }
}

/// <summary>Un sistema en la ventana principal.</summary>
public sealed class Tile(BootGroup group) : Observable
{
    private string label = "";
    private string subtitle = "";
    private ImageSource? icon;
    private bool selected;

    public BootGroup Group { get; } = group;

    public bool IsSelected
    {
        get => selected;
        set
        {
            Set(ref selected, value);
            Set(ref stroke, Resource<Brush>(value ? "AccentFillColorDefaultBrush" : "CardStrokeColorDefaultBrush"), nameof(Stroke));
            Set(ref fill, Resource<Brush>(value ? "SubtleFillColorSecondaryBrush" : "CardBackgroundFillColorDefaultBrush"), nameof(Fill));
            Set(ref thickness, new Thickness(value ? 2 : 1), nameof(StrokeThickness));
        }
    }

    private Brush? stroke = Resource<Brush>("CardStrokeColorDefaultBrush");
    private Brush? fill = Resource<Brush>("CardBackgroundFillColorDefaultBrush");
    private Thickness thickness = new(1);
    public Brush? Stroke => stroke;
    public Brush? Fill => fill;
    public Thickness StrokeThickness => thickness;

    private static T? Resource<T>(string key) where T : class =>
        Application.Current.Resources.TryGetValue(key, out var value) ? value as T : null;

    public string Label { get => label; set => Set(ref label, value); }
    public string Subtitle { get => subtitle; set => Set(ref subtitle, value); }
    public ImageSource? Icon { get => icon; set => Set(ref icon, value); }
    public Visibility ChevronVisibility => Group.Variants.Count > 1 ? Visibility.Visible : Visibility.Collapsed;
}

public enum NodeKind { Section, Group, Variant }

/// <summary>Un nodo del árbol del editor: sección, sistema o variante.</summary>
public sealed class EditorNode : Observable
{
    private string label = "";
    private ImageSource? icon;
    private bool expanded = true;

    public required NodeKind Kind { get; init; }
    public string Scope { get; set; } = "";
    public BootGroup? Group { get; init; }
    public BootEntry? Entry { get; init; }
    public EditorNode? Parent { get; set; }
    public ObservableCollection<EditorNode> Children { get; } = [];

    public string Key => Kind == NodeKind.Group ? Group!.Key : Kind == NodeKind.Variant ? Entry!.Key : "";
    public string Fallback => Kind == NodeKind.Group ? Group!.Label : Entry?.Variant ?? "";
    public string Original => Kind == NodeKind.Section ? "" : Entry!.Title;
    public string Label { get => label; set => Set(ref label, value); }
    public ImageSource? Icon { get => icon; set => Set(ref icon, value); }
    public bool IsExpanded { get => expanded; set => Set(ref expanded, value); }
    public Visibility IconVisibility => Kind == NodeKind.Section ? Visibility.Collapsed : Visibility.Visible;
    public Windows.UI.Text.FontWeight Weight =>
        Kind == NodeKind.Section ? Microsoft.UI.Text.FontWeights.SemiBold : Microsoft.UI.Text.FontWeights.Normal;

    public void Refresh(Preferences preferences)
    {
        if (Kind == NodeKind.Section) return;
        Label = preferences.Label(Key, Fallback);
        Icon = Icons.Get(Group!.Icon, preferences.IconData(Key));
    }
}

public static class Icons
{
    private static readonly string Folder = Path.Combine(AppContext.BaseDirectory, "Assets", "iconos");
    private static readonly Dictionary<string, byte[]> Cache = [];

    public static string AppIconPath => Path.Combine(AppContext.BaseDirectory, "Assets", "selector.ico");

    /// <summary>Icono personalizado (PNG en base64) o, si falta o no es válido, el icono incluido.</summary>
    public static ImageSource? Get(string name, string? data = null)
    {
        if (!string.IsNullOrEmpty(data))
        {
            try
            {
                byte[] bytes = Convert.FromBase64String(data);
                if (bytes.Length > 8) return FromBytes(bytes);
            }
            catch (FormatException) { }
        }
        return Builtin(name);
    }

    public static ImageSource? Builtin(string name)
    {
        if (!Cache.TryGetValue(name, out var bytes))
        {
            string path = Path.Combine(Folder, name + ".png");
            if (!File.Exists(path)) return null;
            bytes = File.ReadAllBytes(path);
            Cache[name] = bytes;
        }
        return FromBytes(bytes);
    }

    private static BitmapImage FromBytes(byte[] bytes)
    {
        var image = new BitmapImage();
        image.SetSource(new MemoryStream(bytes).AsRandomAccessStream());
        return image;
    }

    /// <summary>Convierte una imagen a PNG de 128 px de ancho, como hace el selector de Kubuntu.</summary>
    public static async Task<string> EncodeAsync(StorageFile file)
    {
        using var input = await file.OpenReadAsync();
        var decoder = await BitmapDecoder.CreateAsync(input);
        uint width = 128;
        uint height = Math.Max(1, (uint)Math.Round(128.0 * decoder.PixelHeight / Math.Max(1, decoder.PixelWidth)));
        var transform = new BitmapTransform { ScaledWidth = width, ScaledHeight = height, InterpolationMode = BitmapInterpolationMode.Fant };
        var pixels = await decoder.GetPixelDataAsync(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Straight, transform,
            ExifOrientationMode.RespectExifOrientation, ColorManagementMode.ColorManageToSRgb);
        using var output = new InMemoryRandomAccessStream();
        var encoder = await BitmapEncoder.CreateAsync(BitmapEncoder.PngEncoderId, output);
        encoder.SetPixelData(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Straight, width, height, 96, 96, pixels.DetachPixelData());
        await encoder.FlushAsync();
        var bytes = new byte[output.Size];
        using var reader = new DataReader(output.GetInputStreamAt(0));
        await reader.LoadAsync((uint)output.Size);
        reader.ReadBytes(bytes);
        return Convert.ToBase64String(bytes);
    }
}
