using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;

namespace SelectorGrub.Model;

/// <summary>Bloque de entorno que GRUB lee al arrancar.</summary>
public static partial class Choice
{
    public const string FileName = "selector-grub.env";
    private const string Header = "# GRUB Environment Block\n";
    private const string Prefix = "selector_entry=";

    [GeneratedRegex(@"[\x00-\x1f]")] private static partial Regex Control();

    public static string Read(string? path)
    {
        if (string.IsNullOrEmpty(path) || !File.Exists(path)) return "";
        var bytes = File.ReadAllBytes(path);
        if (bytes.Length != 1024) return "";
        string contents = GrubMenu.Utf8.GetString(bytes);
        if (!contents.StartsWith(Header, StringComparison.Ordinal)) return "";
        string? entry = contents.Split('\n').FirstOrDefault(line => line.StartsWith(Prefix, StringComparison.Ordinal));
        return entry is null ? "" : entry[Prefix.Length..];
    }

    public static string Format(string target)
    {
        if (string.IsNullOrEmpty(target) || Control().IsMatch(target))
            throw new ArgumentException("Entrada de arranque no válida.");
        string contents = $"{Header}{Prefix}{target}\n";
        int padding = 1024 - GrubMenu.Utf8.GetByteCount(contents);
        if (padding < 0) throw new ArgumentException("El identificador es demasiado largo para GRUB.");
        return contents + new string('#', padding);
    }

    public static void Save(string path, string target) => Files.WriteAtomically(path, Format(target));
}

public static partial class Files
{
    private const int MOVEFILE_REPLACE_EXISTING = 0x1;
    private const int MOVEFILE_WRITE_THROUGH = 0x8;

    [LibraryImport("kernel32.dll", EntryPoint = "MoveFileExW", StringMarshalling = StringMarshalling.Utf16, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static partial bool MoveFileEx(string existing, string replacement, int flags);

    /// <summary>Escribe en un temporal del mismo volumen y lo cambia por el original de una vez.</summary>
    public static void WriteAtomically(string path, string text)
    {
        string folder = Path.GetDirectoryName(Path.GetFullPath(path))!;
        string temp = Path.Combine(folder, $".selector-grub-{Guid.NewGuid()}.tmp");
        try
        {
            byte[] data = GrubMenu.Utf8.GetBytes(text);
            using (var stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write))
            {
                stream.Write(data);
                stream.Flush(true);
            }
            if (!MoveFileEx(temp, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
                throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        finally
        {
            if (File.Exists(temp)) File.Delete(temp);
        }
    }

    /// <summary>Localiza un único volumen preparado por el instalador.</summary>
    public static string? FindChoiceFolder()
    {
        var marked = new List<string>();
        foreach (var drive in DriveInfo.GetDrives())
        {
            try
            {
                if (drive.DriveType is not (DriveType.Fixed or DriveType.Removable) || !drive.IsReady) continue;
                string root = drive.RootDirectory.FullName;
                if (DataFolder(root) is { } found) marked.Add(found);
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        return marked.Count == 1 ? marked[0] : null;
    }

    /// <summary>Los datos están en la carpeta selector-grub de la unidad. También vale elegir esa carpeta.</summary>
    private static string? DataFolder(string folder) =>
        new[] { Path.Combine(folder, "selector-grub"), folder }.FirstOrDefault(IsChoiceFolder);

    private static bool IsChoiceFolder(string folder)
    {
        string marker = Path.Combine(folder, "selector-grub.volume");
        return File.Exists(Path.Combine(folder, "menuentries.txt")) &&
               File.Exists(marker) && File.ReadAllText(marker).Trim() == "selector-grub-v2";
    }

    public static string CheckFolder(string folder)
    {
        string found = DataFolder(folder)
            ?? throw new FileNotFoundException($"No se encontraron los datos del selector en {folder}.");
        return Path.GetFullPath(found);
    }
}
