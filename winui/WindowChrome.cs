using System.Runtime.InteropServices;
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

    [LibraryImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool EnableWindow(IntPtr hwnd, [MarshalAs(UnmanagedType.Bool)] bool enable);

    [LibraryImport("user32.dll", EntryPoint = "SetWindowLongPtrW")]
    private static partial IntPtr SetWindowLongPtr(IntPtr hwnd, int index, IntPtr value);

    public static IntPtr Handle(Window window) => WinRT.Interop.WindowNative.GetWindowHandle(window);

    public static void Setup(Window window, UIElement titleBar, Image icon)
    {
        window.ExtendsContentIntoTitleBar = true;
        window.SetTitleBar(titleBar);
        window.AppWindow.TitleBar.PreferredHeightOption = TitleBarHeightOption.Standard;
        if (File.Exists(Icons.AppIconPath)) window.AppWindow.SetIcon(Icons.AppIconPath);
        icon.Source = Icons.Builtin("selector");
        if (window.AppWindow.Presenter is OverlappedPresenter presenter)
        {
            presenter.IsResizable = false;
            presenter.IsMaximizable = false;
            presenter.IsMinimizable = false;
        }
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
    public static void Fit(Window window, FrameworkElement content, double titleBarHeight, Window? over = null, double minWidth = 0)
    {
        if (content.XamlRoot is null) return;
        double scale = content.XamlRoot.RasterizationScale;
        content.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity));
        var size = content.DesiredSize;
        var area = DisplayArea.GetFromWindowId(window.AppWindow.Id, DisplayAreaFallback.Nearest).WorkArea;
        int width = Math.Min((int)Math.Ceiling(Math.Max(size.Width, minWidth) * scale), area.Width);
        int height = Math.Min((int)Math.Ceiling((size.Height + titleBarHeight) * scale), area.Height);
        window.AppWindow.ResizeClient(new SizeInt32(width, height));
        var outer = window.AppWindow.Size;
        var target = over is null
            ? new RectInt32(area.X, area.Y, area.Width, area.Height)
            : new RectInt32(over.AppWindow.Position.X, over.AppWindow.Position.Y, over.AppWindow.Size.Width, over.AppWindow.Size.Height);
        int x = target.X + (target.Width - outer.Width) / 2;
        int y = target.Y + (target.Height - outer.Height) / 2;
        // Que no se salga de la pantalla.
        x = Math.Clamp(x, area.X, Math.Max(area.X, area.X + area.Width - outer.Width));
        y = Math.Clamp(y, area.Y, Math.Max(area.Y, area.Y + area.Height - outer.Height));
        window.AppWindow.Move(new PointInt32(x, y));
    }
}
