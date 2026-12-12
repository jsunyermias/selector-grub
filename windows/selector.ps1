#requires -Version 5.1
param(
    [string]$Carpeta,
    [string]$Preferencias = (Join-Path $env:LOCALAPPDATA 'SelectorGRUB\entradas.json'),
    [switch]$VistaPrevia
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Web.Extensions
. (Join-Path $PSScriptRoot 'modelo.ps1')

$script:IconFolder = Join-Path $PSScriptRoot 'iconos'
$script:Title = 'Selector de arranque GRUB'

function New-Brush {
    param([string]$Color)
    [Windows.Media.BrushConverter]::new().ConvertFromString($Color)
}

function New-Stack {
    param([Windows.Controls.Orientation]$Orientation = 'Vertical')
    $panel = [Windows.Controls.StackPanel]::new()
    $panel.Orientation = $Orientation
    $panel
}

function Get-ImageSource {
    param([string]$Name, [string]$Data)
    if ($Data) {
        $stream = $null
        try {
            $stream = [IO.MemoryStream]::new([Convert]::FromBase64String($Data))
            $bitmap = [Windows.Media.Imaging.BitmapImage]::new()
            $bitmap.BeginInit()
            $bitmap.CacheOption = 'OnLoad'
            $bitmap.StreamSource = $stream
            $bitmap.EndInit()
            $bitmap.Freeze()
            return $bitmap
        } catch {
            # Se usa el icono suministrado si el icono personalizado ya no es válido.
        } finally {
            if ($stream) { $stream.Dispose() }
        }
    }
    if ($Name) {
        $path = Join-Path $script:IconFolder "$Name.png"
        if ([IO.File]::Exists($path)) {
            $bitmap = [Windows.Media.Imaging.BitmapImage]::new([Uri]::new($path))
            $bitmap.Freeze()
            return $bitmap
        }
    }
}

function New-Image {
    param($Source, [double]$Size)
    $image = [Windows.Controls.Image]::new()
    $image.Source = $Source
    $image.Width = $Size
    $image.Height = $Size
    $image
}

function New-Label {
    param([string]$Text)
    $label = [Windows.Controls.TextBlock]::new()
    $label.Text = $Text
    $label.VerticalAlignment = 'Center'
    $label
}

function New-Button {
    param($Window, [string]$Title, [string]$Icon, [string]$Style = 'Standard')
    $button = [Windows.Controls.Button]::new()
    $button.Style = $Window.FindResource($Style)
    if ($Icon) {
        $panel = New-Stack Horizontal
        $panel.Children.Add((New-Image (Get-ImageSource $Icon) 16)) | Out-Null
        if ($Title) {
            $label = New-Label $Title
            $label.Margin = [Windows.Thickness]::new(6, 0, 0, 0)
            $panel.Children.Add($label) | Out-Null
        }
        $button.Content = $panel
    } else {
        $button.Content = $Title
    }
    [Windows.Automation.AutomationProperties]::SetName($button, $Title)
    $button
}

function New-Window {
    param([string]$Title, $Owner)
    $markup = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'ventana.xaml'), $script:Utf8)
    $window = [Windows.Markup.XamlReader]::Parse($markup)
    $window.Title = $Title
    $window.FindName('TitleLabel').Text = $Title
    $window.Icon = Get-ImageSource 'selector'
    $window.FindName('AppIcon').Source = $window.Icon
    $close = $window.FindName('Close')
    $close.Content = New-Image (Get-ImageSource 'cerrar') 17
    $close.Add_Click({ param($sender, $event) [Windows.Window]::GetWindow($sender).Close() })
    $window.Add_PreviewKeyDown({
        param($sender, $event)
        if ($event.Key -eq [Windows.Input.Key]::Escape) {
            $event.Handled = $true
            $sender.Close()
        }
    })
    $window.FindName('TitleBar').Add_MouseLeftButtonDown({
        param($sender, $event)
        [Windows.Window]::GetWindow($sender).DragMove()
    })
    if ($Owner) {
        $window.Owner = $Owner
        $window.ShowInTaskbar = $false
        $window.WindowStartupLocation = 'CenterOwner'
    }
    return $window
}

function Get-GroupIcon {
    param($Settings, $Group)
    $values = $Settings.entries[$Group.Key]
    $data = if ($values) { $values['icon'] } else { '' }
    Get-ImageSource $Group.Icon $data
}

function Get-CurrentEntry {
    param($Group)
    $chosen = $script:AppState.Chosen[$Group.Key]
    if ($chosen) { return $chosen }
    $Group.Variants[0]
}

function Set-SelectedGroup {
    param($Group)
    $script:AppState.Selected = $Group
    foreach ($button in $script:AppState.Tiles.Values) {
        $checked = $button.Tag.Key -ceq $Group.Key
        $button.Background = New-Brush $(if ($checked) { '#203956' } else { '#1c273a' })
        $button.BorderBrush = New-Brush $(if ($checked) { '#7ac8ff' } else { '#38465b' })
        $button.BorderThickness = [Windows.Thickness]::new($(if ($checked) { 2 } else { 1 }))
    }
}

function Open-Variants {
    param($Button)
    $group = $Button.Tag
    if ($group.Variants.Count -lt 2) { return }
    $selected = Get-CurrentEntry $group
    $menu = [Windows.Controls.ContextMenu]::new()
    $menu.Background = New-Brush '#1c273a'
    $menu.Foreground = New-Brush '#eef4ff'
    $menu.PlacementTarget = $Button
    $menu.Placement = 'Bottom'
    foreach ($variant in (Get-Ordered $script:AppState.Settings $group.Key $group.Variants)) {
        $item = [Windows.Controls.MenuItem]::new()
        $item.Header = Get-Label $script:AppState.Settings $variant.Key $variant.Variant
        $item.Foreground = $menu.Foreground
        $item.IsCheckable = $true
        $item.IsChecked = $variant.Key -ceq $selected.Key
        $values = $script:AppState.Settings.entries[$variant.Key]
        if ($values -and $values['icon']) {
            $source = Get-ImageSource '' $values['icon']
            if ($source) { $item.Icon = New-Image $source 16 }
        }
        $item.Tag = @{ Group = $group; Entry = $variant }
        $item.Add_Click({
            param($sender, $event)
            $script:AppState.Chosen[$sender.Tag.Group.Key] = $sender.Tag.Entry
            Set-SelectedGroup $sender.Tag.Group
        })
        $menu.Items.Add($item) | Out-Null
    }
    $Button.ContextMenu = $menu
    $menu.IsOpen = $true
}

function New-Tile {
    param($Group, [bool]$Compact)
    $button = New-Button $script:AppState.Window ''
    $button.Tag = $Group
    $button.Padding = [Windows.Thickness]::new(6, 0, 6, 0)
    $button.Height = if ($Compact) { 32 } else { 128 }
    if (-not $Compact) { $button.Width = 152 }
    $name = Get-Label $script:AppState.Settings $Group.Key $Group.Label
    [Windows.Automation.AutomationProperties]::SetName($button, $name)
    $button.ToolTip = $name
    $panel = if ($Compact) { New-Stack Horizontal } else { New-Stack }
    $panel.Children.Add((New-Image (Get-GroupIcon $script:AppState.Settings $Group) $(if ($Compact) { 20 } else { 64 }))) | Out-Null
    if ($Group.Variants.Count -gt 1) { $name += ' ▾' }
    $label = New-Label $name
    $label.FontWeight = 'SemiBold'
    $label.TextAlignment = 'Center'
    $label.TextTrimming = 'CharacterEllipsis'
    if ($Compact) {
        $label.FontSize = 12
        $label.Margin = [Windows.Thickness]::new(5, 0, 0, 0)
        $label.MaxWidth = 122
    } else {
        $label.FontSize = 15
        $label.Margin = [Windows.Thickness]::new(0, 15, 0, 0)
        $label.MaxWidth = 140
    }
    $panel.Children.Add($label) | Out-Null
    $button.Content = $panel
    $button.Add_GotKeyboardFocus({
        param($sender, $event)
        Set-SelectedGroup $sender.Tag
        $sender.BringIntoView()
    })
    $button.Add_Click({
        param($sender, $event)
        Set-SelectedGroup $sender.Tag
        Open-Variants $sender
    })
    $script:AppState.Tiles[$Group.Key] = $button
    $button
}

function New-Scroll {
    param($Content, [double]$MaxHeight = 690)
    $scroll = [Windows.Controls.ScrollViewer]::new()
    $scroll.HorizontalScrollBarVisibility = 'Auto'
    $scroll.VerticalScrollBarVisibility = 'Auto'
    $scroll.HorizontalContentAlignment = 'Stretch'
    $scroll.Focusable = $false
    $scroll.MaxHeight = $MaxHeight
    $scroll.Content = $Content
    $scroll
}

function Save-Selection {
    param([bool]$Restart)
    if ($VistaPrevia) { $script:AppState.Window.Close(); return }
    try {
        $entry = Get-CurrentEntry $script:AppState.Selected
        Write-TextAtomically $script:AppState.ChoicePath (Format-Choice $entry.Target)
    } catch {
        [Windows.MessageBox]::Show($script:AppState.Window, "No se pudo guardar la selección.`n`n$($_.Exception.Message)", $script:Title, 'OK', 'Error') | Out-Null
        return
    }
    if ($Restart) {
        try {
            $shutdown = Join-Path $env:SystemRoot 'System32\shutdown.exe'
            $message = & $shutdown /r /t 0 2>&1
            if ($LASTEXITCODE -ne 0) { throw ($message -join "`n") }
        } catch {
            [Windows.MessageBox]::Show($script:AppState.Window, "La selección se guardó, pero no se pudo reiniciar.`n`n$($_.Exception.Message)", $script:Title, 'OK', 'Warning') | Out-Null
            return
        }
    }
    $script:AppState.Window.Close()
}

function Update-Selector {
    $window = $script:AppState.Window
    $settings = $script:AppState.Settings
    $script:AppState.Tiles = @{}
    $main = @(Get-Ordered $settings 'main' @($script:AppState.Groups | Where-Object { (Get-Section $settings $_) -eq 'main' }))
    $compact = @(Get-Ordered $settings 'secondary' @($script:AppState.Groups | Where-Object { (Get-Section $settings $_) -eq 'secondary' }))
    $body = New-Stack
    $body.Margin = [Windows.Thickness]::new(20, 14, 20, 14)
    $maxWidth = [Math]::Max(320, [Windows.SystemParameters]::WorkArea.Width - 54)
    $rows = [int][Math]::Floor([Math]::Sqrt($main.Count))
    $columns = if ($rows) { [Math]::Ceiling($main.Count / $rows) } else { 0 }
    $body.Width = [Math]::Min($maxWidth, [Math]::Max(336, 168 * $columns))
    if ($compact.Count) {
        $row = New-Stack Horizontal
        foreach ($group in $compact) {
            $tile = New-Tile $group $true
            $tile.Margin = [Windows.Thickness]::new(0, 0, 8, 0)
            $row.Children.Add($tile) | Out-Null
        }
        $strip = New-Scroll $row 55
        $strip.VerticalScrollBarVisibility = 'Disabled'
        $strip.Margin = [Windows.Thickness]::new(8, 0, 8, 14)
        $body.Children.Add($strip) | Out-Null
    }
    if ($rows) {
        $grid = New-Stack
        $regular = [int][Math]::Floor($main.Count / $rows)
        $extra = $main.Count % $rows
        $index = 0
        for ($r = 0; $r -lt $rows; $r++) {
            $row = New-Stack Horizontal
            $row.HorizontalAlignment = 'Center'
            $limit = $regular + [int]($r -lt $extra)
            for ($c = 0; $c -lt $limit; $c++) {
                $tile = New-Tile $main[$index] $false
                $tile.Margin = [Windows.Thickness]::new(8, 0, 8, 16)
                $row.Children.Add($tile) | Out-Null
                $index++
            }
            $grid.Children.Add($row) | Out-Null
        }
        $body.Children.Add((New-Scroll $grid ([Math]::Max(128, [Windows.SystemParameters]::WorkArea.Height - 170)))) | Out-Null
    }
    $footer = New-Stack Horizontal
    $footer.HorizontalAlignment = 'Center'
    $save = New-Button $window 'Guardar' 'check-oscuro' 'Action'
    $save.IsDefault = $true
    $save.Background = New-Brush '#8ad3ff'
    $save.Foreground = New-Brush '#101b2b'
    $save.Margin = [Windows.Thickness]::new(0, 0, 16, 0)
    $save.Add_Click({ Save-Selection $false })
    $restart = New-Button $window 'Guardar y reiniciar' 'selector' 'Action'
    $restart.Background = New-Brush '#a4303f'
    $restart.Add_Click({ Save-Selection $true })
    $footer.Children.Add($save) | Out-Null
    $footer.Children.Add($restart) | Out-Null
    $body.Children.Add($footer) | Out-Null
    $window.FindName('Body').Content = $body
    Set-SelectedGroup $script:AppState.Selected
}

. (Join-Path $PSScriptRoot 'editor.ps1')

try {
    $folder = Get-ChoiceFolder $Carpeta
    if (-not $folder -and -not $VistaPrevia) {
        Add-Type -AssemblyName System.Windows.Forms
        $chooser = [Windows.Forms.FolderBrowserDialog]::new()
        try {
            $chooser.Description = 'No encuentro el pendrive del selector. Conéctalo y elígelo aquí.'
            $chooser.ShowNewFolderButton = $false
            if ($chooser.ShowDialog() -ne 'OK') { return }
            $folder = Get-ChoiceFolder $chooser.SelectedPath
        } finally {
            $chooser.Dispose()
        }
    }
    $choice = if ($folder) { Join-Path $folder 'selector-grub.env' } else { '' }
    if ($folder) {
        $entries = @(Read-Entries (Join-Path $folder 'menuentries.txt'))
    } else {
        $entries = @(
            New-Entry 'demo-kubuntu' 'Kubuntu GNU/Linux' 'Linux'
            New-Entry 'demo-windows' 'Windows Boot Manager' 'Windows'
            New-Entry 'memtest86+' 'Memory test (mt86+x64)' 'Memtest'
            New-Entry 'uefi-firmware' 'UEFI Firmware Settings' 'UEFI'
        )
    }
    if ($VistaPrevia) { $entries += (New-Entry 'demo-fedora' 'Fedora' 'Linux') }
    if (-not $entries.Count) { throw 'menuentries.txt no contiene entradas de arranque válidas.' }
    $groups = @(Group-Entries $entries)
    $settings = Read-Preferences $Preferencias
    $current = Read-Choice $choice
    $window = New-Window $(if ($VistaPrevia) { "Vista previa · $script:Title" } else { $script:Title })
    $script:AppState = @{
        Window = $window; Groups = $groups; ChoicePath = $choice; Settings = $settings
        Chosen = @{}; Selected = $groups[0]; Tiles = @{}
    }
    foreach ($group in $groups) {
        $match = $group.Variants | Where-Object { $_.Target -ceq $current -or $_.Id -ceq $current } | Select-Object -First 1
        if ($match) {
            $script:AppState.Selected = $group
            $script:AppState.Chosen[$group.Key] = $match
            break
        }
    }
    if (-not $VistaPrevia) {
        $edit = $window.FindName('Edit')
        $edit.Content = New-Image (Get-ImageSource 'lapiz') 17
        $edit.Visibility = 'Visible'
        $edit.Add_Click({ Open-EntryEditor })
    }
    Update-Selector
    $null = $window.ShowDialog()
} catch {
    [Windows.MessageBox]::Show($_.Exception.Message, $script:Title, 'OK', 'Error') | Out-Null
}
