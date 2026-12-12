function New-TextBox {
    param([string]$Text)
    $field = [Windows.Controls.TextBox]::new()
    $field.Text = $Text
    $field.Background = New-Brush '#192333'
    $field.Foreground = New-Brush '#eef4ff'
    $field.BorderBrush = New-Brush '#53627a'
    $field.Padding = [Windows.Thickness]::new(7)
    $field
}

function New-EditorNode {
    param($Parent, $Group, $Entry, [string]$Kind, $Settings)
    $item = [Windows.Controls.TreeViewItem]::new()
    $key = if ($Kind -eq 'group') { $Group.Key } else { $Entry.Key }
    $item.Tag = @{ Kind = $Kind; Group = $Group; Entry = $Entry; Key = $key; Parent = $Parent }
    Set-EditorHeader $item $Settings
    $Parent.Items.Add($item) | Out-Null
    $item
}

function Set-EditorHeader {
    param($Item, $Settings)
    $tag = $Item.Tag
    $row = New-Stack Horizontal
    $row.Margin = [Windows.Thickness]::new(0, 2, 10, 2)
    $fallback = if ($tag.Kind -eq 'group') { $tag.Group.Label } else { $tag.Entry.Variant }
    $values = $Settings.entries[$tag.Key]
    $data = if ($values) { $values['icon'] } else { '' }
    $row.Children.Add((New-Image (Get-ImageSource $tag.Group.Icon $data) 16)) | Out-Null
    $label = New-Label (Get-Label $Settings $tag.Key $fallback)
    $label.MinWidth = 190
    $label.Margin = [Windows.Thickness]::new(6, 0, 12, 0)
    $row.Children.Add($label) | Out-Null
    $original = New-Label $tag.Entry.Title
    $original.Foreground = New-Brush '#a9b6c9'
    $original.ToolTip = $tag.Entry.Title
    $row.Children.Add($original) | Out-Null
    $Item.Header = $row
}

function Update-EditorControls {
    param($Window)
    $state = $Window.Tag
    $item = $state.Tree.SelectedItem
    $entry = $item -and $item.Tag.Kind -in 'group', 'variant'
    foreach ($button in @($state.Edit, $state.Info, $state.Up, $state.Down, $state.Section)) {
        $button.IsEnabled = $false
    }
    $state.Section.Content = 'Cambiar de sección'
    if (-not $entry) { return }
    $state.Edit.IsEnabled = $true
    $state.Info.IsEnabled = $true
    $parent = $item.Tag.Parent
    $index = $parent.Items.IndexOf($item)
    $state.Up.IsEnabled = $index -gt 0
    $state.Down.IsEnabled = $index + 1 -lt $parent.Items.Count
    if ($item.Tag.Kind -eq 'group') {
        $state.Section.IsEnabled = $true
        $state.Section.Content = if ($parent.Tag.Scope -eq 'main') { 'Hacer secundaria' } else { 'Hacer principal' }
    }
}

function Open-EntryDetails {
    param($Editor, $Item)
    $key = $Item.Tag.Key
    $entry = $Item.Tag.Entry
    $group = $Item.Tag.Group
    $values = $Editor.Tag.Settings.entries[$key]
    $title = if ($values) { $values['title'] } else { '' }
    $data = if ($values) { $values['icon'] } else { '' }
    $dialog = New-Window 'Editar entrada' $Editor
    $body = New-Stack
    $body.Width = 345
    $body.Margin = [Windows.Thickness]::new(11, 3, 11, 11)
    $field = New-TextBox $title
    [Windows.Automation.AutomationProperties]::SetName($field, 'Título')
    $field.ToolTip = if ($Item.Tag.Kind -eq 'group') { $group.Label } else { $entry.Variant }
    $field.Margin = [Windows.Thickness]::new(0, 0, 0, 6)
    $body.Children.Add($field) | Out-Null
    $row = New-Stack Horizontal
    $image = New-Image (Get-ImageSource $group.Icon $data) 25
    $row.Children.Add($image) | Out-Null
    $icon = New-Button $dialog 'Editar icono'
    $restore = New-Button $dialog 'Restaurar'
    $accept = New-Button $dialog '' 'aceptar'
    [Windows.Automation.AutomationProperties]::SetName($accept, 'Aceptar')
    $accept.ToolTip = 'Aceptar'
    $accept.Background = New-Brush '#227747'
    $accept.Width = 34
    $accept.IsDefault = $true
    foreach ($button in @($icon, $restore, $accept)) {
        $button.Height = 34
        $button.Margin = [Windows.Thickness]::new(7, 0, 0, 0)
        $row.Children.Add($button) | Out-Null
    }
    $dialog.Tag = @{ Field = $field; Image = $image; Icon = $data; DefaultIcon = $group.Icon }
    $icon.Add_Click({
        param($sender, $event)
        $window = [Windows.Window]::GetWindow($sender)
        $picker = [Microsoft.Win32.OpenFileDialog]::new()
        $picker.Title = 'Elegir icono'
        $picker.Filter = 'Imágenes|*.png;*.jpg;*.jpeg;*.bmp;*.ico;*.gif;*.tif;*.tiff'
        if (-not $picker.ShowDialog($window)) { return }
        try {
            $bitmap = [Windows.Media.Imaging.BitmapImage]::new()
            $bitmap.BeginInit()
            $bitmap.UriSource = [Uri]::new($picker.FileName)
            $bitmap.DecodePixelWidth = 128
            $bitmap.CacheOption = 'OnLoad'
            $bitmap.EndInit()
            $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
            $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
            $stream = [IO.MemoryStream]::new()
            try {
                $encoder.Save($stream)
                $window.Tag.Icon = [Convert]::ToBase64String($stream.ToArray())
            } finally {
                $stream.Dispose()
            }
            $window.Tag.Image.Source = $bitmap
        } catch {
            [Windows.MessageBox]::Show($window, "No se pudo abrir la imagen.`n`n$($_.Exception.Message)", 'Editar entrada', 'OK', 'Warning') | Out-Null
        }
    })
    $restore.Add_Click({
        param($sender, $event)
        $window = [Windows.Window]::GetWindow($sender)
        $window.Tag.Field.Clear()
        $window.Tag.Icon = ''
        $window.Tag.Image.Source = Get-ImageSource $window.Tag.DefaultIcon
    })
    $accept.Add_Click({
        param($sender, $event)
        $window = [Windows.Window]::GetWindow($sender)
        $window.DialogResult = $true
    })
    $body.Children.Add($row) | Out-Null
    $dialog.FindName('Body').Content = $body
    $dialog.Add_ContentRendered({ param($sender, $event) $sender.Tag.Field.Focus() | Out-Null; $sender.Tag.Field.SelectAll() })
    if ($dialog.ShowDialog()) {
        $updated = @{}
        if ($values -and $values['section']) { $updated['section'] = $values['section'] }
        if ($field.Text.Trim()) { $updated['title'] = $field.Text.Trim() }
        if ($dialog.Tag.Icon) { $updated['icon'] = $dialog.Tag.Icon }
        $Editor.Tag.Settings.entries[$key] = $updated
        Set-EditorHeader $Item $Editor.Tag.Settings
    }
}

function Show-EntryInfo {
    param($Editor, $Item)
    $tag = $Item.Tag
    $entry = $tag.Entry
    $preferences = $Editor.Tag.Settings
    $fallback = if ($tag.Kind -eq 'group') { $tag.Group.Label } else { $entry.Variant }
    $lines = [Collections.Generic.List[string]]::new()
    $lines.Add("Título en el selector`n$(Get-Label $preferences $tag.Key $fallback)")
    $lines.Add("Nombre original en GRUB`n$($entry.Title)")
    $lines.Add("Tipo`n$($entry.Type)")
    $lines.Add("Identificador en GRUB`n$($entry.Leaf)")
    if ($entry.Leaf -cne $entry.Id) { $lines.Add("Ruta completa en GRUB`n$($entry.Id)") }
    if ($entry.Target -cne $entry.Id) { $lines.Add("Valor que se guarda`n$($entry.Target)") }
    if ($entry.Kernel) { $lines.Add("Kernel`n$($entry.Kernel)`n`nModo`n$($entry.Mode)") }
    $values = $preferences.entries[$tag.Key]
    $icon = if ($values -and $values['icon']) { 'Personalizado' } else { 'Predeterminado' }
    $lines.Add("Icono`n$icon")
    if ($tag.Kind -eq 'group' -and $tag.Group.Variants.Count -gt 1) {
        $variants = @(Get-Ordered $preferences $tag.Group.Key $tag.Group.Variants |
            ForEach-Object { '• ' + (Get-Label $preferences $_.Key $_.Variant) })
        $lines.Add("Variantes ($($variants.Count))`n$($variants -join "`n")")
    }
    $dialog = New-Window 'Información de la entrada' $Editor
    $field = New-TextBox ($lines -join "`n`n")
    $field.IsReadOnly = $true
    $field.TextWrapping = 'Wrap'
    $field.VerticalScrollBarVisibility = 'Auto'
    $field.Width = 465
    $field.Height = 415
    $field.Margin = [Windows.Thickness]::new(11, 3, 11, 11)
    $dialog.FindName('Body').Content = $field
    $dialog.ShowDialog() | Out-Null
}

function Move-EditorEntry {
    param($Window, [int]$Direction)
    $item = $Window.Tag.Tree.SelectedItem
    if (-not $item) { return }
    $parent = $item.Tag.Parent
    $from = $parent.Items.IndexOf($item)
    $to = $from + $Direction
    if ($to -lt 0 -or $to -ge $parent.Items.Count) { return }
    $parent.Items.RemoveAt($from)
    $parent.Items.Insert($to, $item)
    $item.IsSelected = $true
    Update-EditorControls $Window
}

function Set-EditorSection {
    param($Window)
    $item = $Window.Tag.Tree.SelectedItem
    if (-not $item -or $item.Tag.Kind -ne 'group') { return }
    $from = $item.Tag.Parent
    $scope = $from.Tag.Scope
    $target = if ($scope -eq 'main') { 'secondary' } else { 'main' }
    $destination = $Window.Tag.Sections[$target]
    $from.Items.Remove($item)
    $item.Tag.Parent = $destination
    $destination.Items.Add($item) | Out-Null
    $destination.IsExpanded = $true
    $item.IsSelected = $true
    $draft = $Window.Tag.Settings
    if (-not $draft.entries[$item.Tag.Key]) { $draft.entries[$item.Tag.Key] = @{} }
    $draft.entries[$item.Tag.Key]['section'] = $target
    $draft.order[$scope] = @($draft.order[$scope] | Where-Object { $_ -cne $item.Tag.Key })
    Update-EditorControls $Window
}

function Save-Editor {
    param($Window)
    $state = $Window.Tag
    foreach ($scope in @('main', 'secondary')) {
        $root = $state.Sections[$scope]
        $groups = @($root.Items | ForEach-Object { $_.Tag.Key })
        Set-VisibleOrder $state.Settings $scope $groups
        foreach ($item in $root.Items) {
            if ($item.HasItems) {
                Set-VisibleOrder $state.Settings $item.Tag.Key @($item.Items | ForEach-Object { $_.Tag.Key })
            }
        }
    }
    try {
        $parent = [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($Preferencias))
        [IO.Directory]::CreateDirectory($parent) | Out-Null
        $json = ConvertTo-Json -InputObject $state.Settings -Depth 12
        Write-TextAtomically ([IO.Path]::GetFullPath($Preferencias)) ($json + "`n")
    } catch {
        [Windows.MessageBox]::Show($Window, "No se pudieron guardar las preferencias.`n`n$($_.Exception.Message)", 'Personalizar entradas', 'OK', 'Error') | Out-Null
        return
    }
    $script:AppState.Settings = $state.Settings
    $Window.DialogResult = $true
}

function Open-EntryEditor {
    $settings = [Web.Script.Serialization.JavaScriptSerializer]::new()
    $settings.MaxJsonLength = [int]::MaxValue
    $draft = $settings.DeserializeObject((ConvertTo-Json -InputObject $script:AppState.Settings -Depth 12))
    $editor = New-Window 'Personalizar entradas' $script:AppState.Window
    $body = New-Stack
    $body.Width = 610
    $body.Margin = [Windows.Thickness]::new(11, 3, 11, 11)
    $tree = [Windows.Controls.TreeView]::new()
    $tree.Height = [Math]::Min(345, [Math]::Max(180, [Windows.SystemParameters]::WorkArea.Height - 145))
    $tree.Background = New-Brush '#192333'
    $tree.Foreground = New-Brush '#eef4ff'
    $tree.BorderBrush = New-Brush '#53627a'
    [Windows.Controls.ScrollViewer]::SetHorizontalScrollBarVisibility($tree, 'Auto')
    [Windows.Automation.AutomationProperties]::SetName($tree, 'Entradas de arranque')
    $body.Children.Add($tree) | Out-Null

    $footer = [Windows.Controls.DockPanel]::new()
    $footer.LastChildFill = $false
    $footer.Margin = [Windows.Thickness]::new(0, 8, 0, 0)
    $save = New-Button $editor 'Guardar' 'guardar'
    $save.Background = New-Brush '#227747'
    [Windows.Controls.DockPanel]::SetDock($save, 'Right')
    $footer.Children.Add($save) | Out-Null
    $up = New-Button $editor '' 'subir'
    $down = New-Button $editor '' 'bajar'
    $up.ToolTip = 'Subir'
    $down.ToolTip = 'Bajar'
    [Windows.Automation.AutomationProperties]::SetName($up, 'Subir')
    [Windows.Automation.AutomationProperties]::SetName($down, 'Bajar')
    $edit = New-Button $editor 'Editar entrada' 'lapiz'
    $info = New-Button $editor 'Ver más' 'informacion'
    $section = New-Button $editor 'Cambiar de sección'
    $section.MinWidth = 125
    foreach ($button in @($up, $down, $edit, $info, $section)) {
        $button.Margin = [Windows.Thickness]::new(0, 0, 6, 0)
        $footer.Children.Add($button) | Out-Null
    }
    $body.Children.Add($footer) | Out-Null
    $editor.FindName('Body').Content = $body
    $editor.Tag = @{
        Settings = $draft; Tree = $tree; Up = $up; Down = $down; Edit = $edit
        Info = $info; Section = $section; Sections = @{}
    }
    $currentItem = $null
    foreach ($scope in @('main', 'secondary')) {
        $root = [Windows.Controls.TreeViewItem]::new()
        $root.Header = if ($scope -eq 'main') { 'Principales' } else { 'Secundarias' }
        $root.Tag = @{ Kind = 'section'; Scope = $scope }
        $root.IsExpanded = $true
        $tree.Items.Add($root) | Out-Null
        $editor.Tag.Sections[$scope] = $root
        $groups = @($script:AppState.Groups | Where-Object { (Get-Section $draft $_) -eq $scope })
        foreach ($group in (Get-Ordered $draft $scope $groups)) {
            $item = New-EditorNode $root $group $group.Entry 'group' $draft
            if ($group.Key -ceq $script:AppState.Selected.Key) { $currentItem = $item }
            if ($group.Variants.Count -gt 1) {
                foreach ($variant in (Get-Ordered $draft $group.Key $group.Variants)) {
                    New-EditorNode $item $group $variant 'variant' $draft | Out-Null
                }
            }
        }
    }
    $tree.Add_SelectedItemChanged({ param($sender, $event) Update-EditorControls ([Windows.Window]::GetWindow($sender)) })
    $up.Add_Click({ param($sender, $event) Move-EditorEntry ([Windows.Window]::GetWindow($sender)) -1 })
    $down.Add_Click({ param($sender, $event) Move-EditorEntry ([Windows.Window]::GetWindow($sender)) 1 })
    $section.Add_Click({ param($sender, $event) Set-EditorSection ([Windows.Window]::GetWindow($sender)) })
    $edit.Add_Click({
        param($sender, $event)
        $window = [Windows.Window]::GetWindow($sender)
        Open-EntryDetails $window $window.Tag.Tree.SelectedItem
    })
    $info.Add_Click({
        param($sender, $event)
        $window = [Windows.Window]::GetWindow($sender)
        Show-EntryInfo $window $window.Tag.Tree.SelectedItem
    })
    $save.Add_Click({ param($sender, $event) Save-Editor ([Windows.Window]::GetWindow($sender)) })
    if ($currentItem) { $currentItem.IsSelected = $true }
    Update-EditorControls $editor
    if ($editor.ShowDialog()) { Update-Selector }
}
