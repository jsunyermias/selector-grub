using System.Runtime.InteropServices;
using Microsoft.UI.Input;
using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Foundation;
using Windows.Graphics;

namespace SelectorGrub;

/// <summary>Aspecto y tamaño comunes de las ventanas: barra de título propia, sin redimensionar ni minimizar.</summary>
public static partial class WindowChrome
{
    private const int GWLP_HWNDPARENT = -8;
    private const int WindowCornerPreference = 33;
    private const int RoundWindowCorners = 2;

    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool EnableWindow(IntPtr hwnd, [MarshalAs(UnmanagedType.Bool)] bool enable);

    [LibraryImport("user32.dll", EntryPoint = "SetWindowLongPtrW")]
    private static partial IntPtr SetWindowLongPtr(IntPtr hwnd, int index, IntPtr value);

    [LibraryImport("dwmapi.dll")]
    private static partial int DwmSetWindowAttribute(IntPtr hwnd, int attribute, in int value, uint valueSize);

    public static IntPtr Handle(Window window) => WinRT.Interop.WindowNative.GetWindowHandle(window);

    public static void Setup(Window window, UIElement titleBar, Image icon)
    {
        window.ExtendsContentIntoTitleBar = true;
        window.SetTitleBar(titleBar);
        window.AppWindow.TitleBar.PreferredHeightOption = TitleBarHeightOption.Standard;
        if (OperatingSystem.IsWindowsVersionAtLeast(10, 0, 22000))
            DwmSetWindowAttribute(Handle(window), WindowCornerPreference, RoundWindowCorners, sizeof(int));
        if (File.Exists(Icons.AppIconPath)) window.AppWindow.SetIcon(Icons.AppIconPath);
        icon.Source = Icons.Builtin("selector");
        if (window.AppWindow.Presenter is OverlappedPresenter presenter)
        {
            presenter.IsResizable = false;
            presenter.IsMaximizable = false;
            presenter.IsMinimizable = false;
        }
    }

    public static void SetInteractiveTitleControl(Window window, FrameworkElement control)
    {
        if (control.XamlRoot is null || control.ActualWidth == 0) return;
        double scale = control.XamlRoot.RasterizationScale;
        var bounds = control.TransformToVisual(null)
            .TransformBounds(new Rect(0, 0, control.ActualWidth, control.ActualHeight));
        InputNonClientPointerSource.GetForWindowId(window.AppWindow.Id)
            .SetRegionRects(NonClientRegionKind.Passthrough,
            [
                new RectInt32(
                    (int)Math.Round(bounds.X * scale), (int)Math.Round(bounds.Y * scale),
                    (int)Math.Round(bounds.Width * scale), (int)Math.Round(bounds.Height * scale)),
            ]);
    }

    public static void ApplyTheme(Window window, FrameworkElement root, string theme)
    {
        root.RequestedTheme = theme switch
        {
            "light" => ElementTheme.Light,
            "dark" => ElementTheme.Dark,
            _ => ElementTheme.Default,
        };
        window.AppWindow.TitleBar.PreferredTheme = theme switch
        {
            "light" => TitleBarTheme.Light,
            "dark" => TitleBarTheme.Dark,
            _ => TitleBarTheme.UseDefaultAppMode,
        };
    }

    /// <summary>
    /// Hace que <paramref name="dialog"/> pertenezca a <paramref name="owner"/>: queda siempre encima,
    /// sin botón propio en la barra de tareas, y la ventana propietaria no responde hasta que se cierra.
    /// </summary>
    public static void ShowModal(Window dialog, Window owner, Action closed)
    {
        IntPtr ownerHandle = Handle(owner);
        SetWindowLongPtr(Handle(dialog), GWLP_HWNDPARENT, ownerHandle);
        dialog.AppWindow.IsShownInSwitchers = false;
        EnableWindow(ownerHandle, false);
        dialog.Closed += (_, _) =>
        {
            EnableWindow(ownerHandle, true);
            owner.Activate();
            closed();
        };
        dialog.Activate();
    }

    /// <summary>Ajusta la ventana al contenido y la centra en la pantalla o sobre otra ventana.</summary>
    public static void Fit(Window window, FrameworkElement content, double titleBarHeight, Window? over = null, double minWidth = 0, bool keepTop = false)
    {
        if (content.XamlRoot is null) return;
        double scale = content.XamlRoot.RasterizationScale;
        content.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity));
        var size = content.DesiredSize;
        var area = DisplayArea.GetFromWindowId(window.AppWindow.Id, DisplayAreaFallback.Nearest).WorkArea;
        int width = Math.Min((int)Math.Ceiling(Math.Max(size.Width, minWidth) * scale), area.Width);
        int height = Math.Min((int)Math.Ceiling((size.Height + titleBarHeight) * scale), area.Height);
        var previous = window.AppWindow.Position;
        var previousSize = window.AppWindow.Size;
        if (window.AppWindow.ClientSize.Width != width || window.AppWindow.ClientSize.Height != height)
            window.AppWindow.ResizeClient(new SizeInt32(width, height));
        var outer = window.AppWindow.Size;
        var target = over is null
            ? new RectInt32(area.X, area.Y, area.Width, area.Height)
            : new RectInt32(over.AppWindow.Position.X, over.AppWindow.Position.Y, over.AppWindow.Size.Width, over.AppWindow.Size.Height);
        int x = keepTop ? previous.X + (previousSize.Width - outer.Width) / 2 : target.X + (target.Width - outer.Width) / 2;
        int y = keepTop ? previous.Y : target.Y + (target.Height - outer.Height) / 2;
        // Que no se salga de la pantalla.
        x = Math.Clamp(x, area.X, Math.Max(area.X, area.X + area.Width - outer.Width));
        y = Math.Clamp(y, area.Y, Math.Max(area.Y, area.Y + area.Height - outer.Height));
        window.AppWindow.Move(new PointInt32(x, y));
    }
}
