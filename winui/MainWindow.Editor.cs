using Microsoft.UI.Xaml;

namespace SelectorGrub;

/// <summary>Abre «Personalizar entradas» en su propia ventana, encima de esta.</summary>
public sealed partial class MainWindow
{
    private EditorWindow? editor;

    private void OnOpenEditor(object sender, RoutedEventArgs e)
    {
        if (editor is not null)
        {
            editor.Activate();
            return;
        }
        editor = new EditorWindow(this, groups, selected, preferences, options.PreferencesPath);
        editor.Saved += saved =>
        {
            preferences = saved;
            BuildSelector();
            FitWindow();
        };
        WindowChrome.ShowModal(editor, this, closed: () =>
        {
            editor = null;
            FocusSelected();
        });
    }
}
