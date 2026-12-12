# Formato compartido con el selector de Kubuntu.
$script:Utf8 = [Text.UTF8Encoding]::new($false, $true)
$script:EnvHeader = "# GRUB Environment Block`n"
$script:EnvEntry = 'selector_entry='

function Test-ChoiceFolder {
    param([string]$Folder)
    $marker = Join-Path $Folder 'selector-grub.volume'
    return [IO.File]::Exists((Join-Path $Folder 'menuentries.txt')) -and
        [IO.File]::Exists($marker) -and [IO.File]::ReadAllText($marker).Trim() -ceq 'selector-grub-v2'
}

function Get-ChoiceFolder {
    param([string]$ExplicitFolder)
    if ($ExplicitFolder) {
        foreach ($candidate in (Join-Path $ExplicitFolder 'selector-grub'), $ExplicitFolder) {
            if (Test-ChoiceFolder $candidate) { return (Get-Item -LiteralPath $candidate).FullName }
        }
        throw "No se encontraron los datos del selector en $ExplicitFolder."
    }
    $marked = @()
    $volumes = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -in 'Fixed', 'Removable' -and $_.IsReady }
    foreach ($volume in $volumes) {
        $root = $volume.RootDirectory.FullName
        foreach ($candidate in (Join-Path $root 'selector-grub'), $root) {
            if (Test-ChoiceFolder $candidate) { $marked += $candidate; break }
        }
    }
    if ($marked.Count -eq 1) { return $marked[0] }
}

function Read-Entries {
    param([string]$Path)
    $fields = @{}
    foreach ($line in [IO.File]::ReadAllLines($Path, $script:Utf8)) {
        if ($line -match '^id=(.+)$') {
            $fields = @{ Id = $Matches[1] }
        } elseif ($fields.ContainsKey('Id') -and $line -match '^(title|os|group|group_label|kernel|mode)=(.*)$') {
            $fields[$Matches[1]] = $Matches[2]
            if ($fields.ContainsKey('title') -and $fields.ContainsKey('os')) {
                $id = $fields.Id
                if (@($id.Split('>') | Where-Object { -not $_.Trim() }).Count -eq 0) {
                    $title = $fields.title
                    if (-not $title) { $title = $id }
                    New-Entry $id $title $fields.os $fields
                }
                $fields = @{}
            }
        }
    }
}

function New-Entry {
    param([string]$Id, [string]$Title, [string]$Type, [hashtable]$Metadata)
    $path = $Id.Split('>')
    $leaf = $path[-1]
    $label = ($Title -split ', with Linux ', 2)[0]
    $variant = $Title
    $kernel = ''
    $mode = ''
    $icon = 'equipo'
    $group = @('entry', $Id)
    $simple = $leaf -match '^(?:osprober-)?gnulinux-simple-'
    if ($simple) {
        $variant = 'Arranque normal'
    }
    if ($leaf -match '^((?:osprober-)?gnulinux)-(.+)-(advanced|recovery)-(.+)$') {
        $kernel = $Matches[2]
        $mode = if ($Matches[3] -eq 'recovery') { 'Recuperación' } else { 'Normal' }
        $group = @('linux') + @($path | Select-Object -SkipLast 1) + @($Matches[1], $Matches[4])
        $variant = "Linux $kernel"
        if ($mode -eq 'Recuperación') { $variant += ' · Recuperación' }
    }
    for ($i = 0; $i -lt $path.Count; $i++) {
        if ($path[$i] -match '^((?:osprober-)?gnulinux)-(simple|advanced)-(.+)$') {
            $group = @('linux') + @($path | Select-Object -First $i) + @($Matches[1], $Matches[3])
            break
        }
    }
    switch ($Type) {
        'Windows' {
            $icon = 'windows'
            if ($Title -like 'Windows Boot Manager*') { $label = 'Windows' }
        }
        'Linux' { $icon = 'linux' }
        'UEFI' {
            $icon = 'firmware'
            if ($leaf -eq 'uefi-firmware') { $label = 'UEFI' }
        }
        'Memtest' {
            $icon = 'memoria'
            $label = 'Memtest'
            if ($leaf -like 'memtest*') { $group = @('memtest') + @($path | Select-Object -SkipLast 1) }
            if ($Title -match '^Memory test \((.*)\)$') {
                $variant = $Matches[1].Replace('serial console', 'consola serie')
            }
        }
    }
    foreach ($distribution in @('kubuntu', 'ubuntu', 'debian', 'fedora', 'archlinux')) {
        if ($Title.ToLowerInvariant().Replace('arch linux', 'archlinux').Contains($distribution)) {
            $icon = $distribution
            break
        }
    }
    if ($label -eq 'Kubuntu GNU/Linux') { $label = 'Kubuntu' }
    if ($Metadata) {
        if ($Metadata.group) {
            $group = @('explicit') + @($path | Select-Object -SkipLast 1) + @($Metadata.group)
        }
        if ($Metadata.group_label) { $label = $Metadata.group_label }
        if ($Metadata.kernel) {
            $kernel = $Metadata.kernel
            $mode = if ($Metadata.mode -eq 'recovery') { 'Recuperación' } else { 'Normal' }
            $variant = "Linux $kernel"
            if ($mode -eq 'Recuperación') { $variant += ' · Recuperación' }
        }
    }
    [pscustomobject]@{
        Id = $Id; Leaf = $leaf; Target = $Id; Title = $Title; Type = $Type
        Label = $label; Variant = $variant; Kernel = $kernel; Mode = $mode
        Icon = $icon; Identity = $group; Simple = $simple; Key = ''
    }
}

function Get-Key {
    param([string[]]$Parts)
    '[' + (($Parts | ForEach-Object { ConvertTo-Json -InputObject $_ -Compress }) -join ', ') + ']'
}

function Group-Entries {
    param([object[]]$Entries)
    $unique = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $groups = [Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
    $entriesById = @{}
    $distinct = @(
        foreach ($entry in $Entries) {
            if ($unique.Add((Get-Key @($entry.Id, $entry.Title, $entry.Type)))) {
                $entriesById[$entry.Id] = 1 + [int]$entriesById[$entry.Id]
                $entry
            }
        }
    )
    foreach ($entry in $distinct) {
        if ($entriesById[$entry.Id] -gt 1) {
            $prefix = $entry.Id.Substring(0, $entry.Id.Length - $entry.Leaf.Length)
            $entry.Target = $prefix + $entry.Title
        }
        $identity = $entry.Identity
        if ($identity[0] -eq 'entry') { $identity = @('entry', $entry.Target) }
        $key = Get-Key $identity
        if (-not $groups.Contains($key)) { $groups[$key] = [Collections.Generic.List[object]]::new() }
        $entry.Key = Get-Key @('variant', $key, $entry.Target)
        if ($entry.Simple) { $groups[$key].Insert(0, $entry) } else { $groups[$key].Add($entry) }
    }
    foreach ($key in $groups.Keys) {
        $variants = $groups[$key]
        $first = $variants[0]
        $default = if ($first.Type -in 'Memtest', 'UEFI') { 'secondary' } else { 'main' }
        [pscustomobject]@{
            Key = $key; Label = $first.Label; Icon = $first.Icon; Entry = $first
            Variants = $variants.ToArray(); Section = $default
        }
    }
}

function Read-Choice {
    param([string]$Path)
    if (-not $Path -or -not [IO.File]::Exists($Path)) { return '' }
    $bytes = [IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -ne 1024) { return '' }
    $contents = $script:Utf8.GetString($bytes)
    if (-not $contents.StartsWith($script:EnvHeader)) { return '' }
    foreach ($line in $contents.Split([char]10)) {
        if ($line.StartsWith($script:EnvEntry)) { return $line.Substring($script:EnvEntry.Length) }
    }
    ''
}

function Format-Choice {
    param([string]$Target)
    if (-not $Target -or $Target -match '[\x00-\x1f]') { throw 'Entrada de arranque no válida.' }
    $contents = $script:EnvHeader + $script:EnvEntry + $Target + "`n"
    $padding = 1024 - $script:Utf8.GetByteCount($contents)
    if ($padding -lt 0) { throw 'El identificador es demasiado largo para GRUB.' }
    $contents + ('#' * $padding)
}

function Write-TextAtomically {
    param([string]$Path, [string]$Text)
    if (-not ('SelectorGrub.NativeMethods' -as [type])) {
        Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
namespace SelectorGrub {
    public static class NativeMethods {
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern bool MoveFileEx(string existing, string replacement, int flags);
    }
}
'@
    }
    $temp = [IO.Path]::Combine([IO.Path]::GetDirectoryName($Path), ".selector-grub-$([guid]::NewGuid()).tmp")
    try {
        $data = $script:Utf8.GetBytes($Text)
        $stream = [IO.File]::Open($temp, [IO.FileMode]::CreateNew)
        try {
            $stream.Write($data, 0, $data.Length)
            $stream.Flush($true)
        } finally {
            $stream.Dispose()
        }
        # MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH, en el mismo volumen.
        if (-not [SelectorGrub.NativeMethods]::MoveFileEx($temp, $Path, 9)) {
            throw [ComponentModel.Win32Exception]::new([Runtime.InteropServices.Marshal]::GetLastWin32Error())
        }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}

function Read-Preferences {
    param([string]$Path)
    $result = @{ entries = @{}; order = @{} }
    if ([IO.File]::Exists($Path)) {
        $json = [IO.File]::ReadAllText($Path, $script:Utf8)
        $raw = [Web.Script.Serialization.JavaScriptSerializer]::new()
        $raw.MaxJsonLength = [int]::MaxValue
        $parsed = $raw.DeserializeObject($json)
        if ($parsed -isnot [Collections.IDictionary]) { throw "Preferencias no válidas en $Path." }
        foreach ($key in @('entries', 'order')) {
            if ($parsed[$key] -is [Collections.IDictionary]) { $result[$key] = $parsed[$key] }
        }
    }
    $result
}

function Get-Label {
    param($Preferences, [string]$Key, [string]$Default)
    $item = $Preferences.entries[$Key]
    if ($item -and -not [string]::IsNullOrWhiteSpace($item['title'])) { return $item['title'] }
    $Default
}

function Get-Section {
    param($Preferences, $Group)
    $item = $Preferences.entries[$Group.Key]
    if ($item -and $item['section'] -in 'main', 'secondary') { return $item['section'] }
    $Group.Section
}

function Get-Ordered {
    param($Preferences, [string]$Scope, [object[]]$Items)
    # Solo se ordenan los visibles: los que desaparezcan siguen en las preferencias.
    $positions = @{}
    $index = 0
    foreach ($key in $Preferences.order[$Scope]) { $positions[[string]$key] = $index; $index++ }
    $original = @{}
    for ($i = 0; $i -lt $Items.Count; $i++) { $original[$Items[$i].Key] = $i }
    $Items | Sort-Object @{ Expression = { if ($positions.ContainsKey($_.Key)) { $positions[$_.Key] } else { $positions.Count + $original[$_.Key] } } }
}

function Set-VisibleOrder {
    param($Preferences, [string]$Scope, [string[]]$Visible)
    $next = 0
    $order = @(
        foreach ($key in $Preferences.order[$Scope]) {
            if ($key -cin $Visible) { $Visible[$next]; $next++ } else { $key }
        }
        for (; $next -lt $Visible.Count; $next++) { $Visible[$next] }
    )
    $Preferences.order[$Scope] = $order
}
