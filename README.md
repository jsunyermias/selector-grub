# Selector GRUB

[Leer en español](README.es.md)

Choose which operating system starts next from either Linux or Windows. The selection is stored on a FAT32 data partition on an internal or external drive.

![Boot selector window](capturas/selector.png)

## Install

1. Set aside an existing FAT32 data partition on a storage drive or create one with your partitioning tool.
2. On Linux, download and install **selector-grub.deb** from [Releases](https://github.com/jsunyermias/selector-grub/releases/latest). Open **Choose boot system** from your application menu, select the partition and click **Use this partition**.
3. On Windows, download and run **Instalar-SelectorGRUB.exe** from the same release. Open **Selector GRUB**, choose a system and click **Save and restart**. The selection stays in effect until you change it.

On Fedora, Arch and other Linux distributions, download the source and run `bash instalar.sh`. Use `bash instalar.sh --desinstalar` to remove it.

## Languages

Open **Settings → Appearance** using the gear in the title bar. Language and theme both follow the system by default. The app uses English if none of the system’s preferred languages is available. Choose **Light**, **Dark**, or **Follow system** for the theme. Saving a language change automatically reopens the app. Saving other appearance settings closes Settings. Available languages are English, Spanish, Catalan, French, German, Italian, Brazilian Portuguese, Dutch, Polish and Japanese. The Windows installer has its own language selector.

## Troubleshooting

- **The USB drive is unplugged.** GRUB uses its usual boot option. Plug the drive back in to apply your saved choice again.
- **The drive is missing from the selector.** Check that it uses FAT32. The app creates a small folder named `selector-grub` and leaves your existing files intact. Formatting a USB drive erases its contents.
- **The saved choice has no effect.** Try another USB port or disable Fast Boot in the firmware settings so the drive is available when GRUB starts.
- **An operating system is missing.** Check whether it appears in the GRUB menu. If you have several Linux installations, install the selector on the one that provides that menu.
- **Restore the previous boot behavior.** Open **Settings → Boot options** in the Linux selector and click **Deactivate**, or uninstall the app.

## Development

- Preview the Linux app with `python3 selector.py --preview`.
- Run tests with `python3 -m unittest discover -s tests` after installing the GRUB tools.
- Build the Linux package with `bash paquetes/crear-deb.sh 1.0.0`.
- See [the Windows build instructions](winui/LEEME.txt). The installer requires Inno Setup 6.5 or later.
- Add or edit translations in [locales](locales). Both apps use `en.json` for missing translations and require matching numbered format placeholders in each language.

Pushing a version tag such as `v1.0.0` creates a draft release with both installers.

## License

[GPL-3.0](LICENSE). The [Papirus icons](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) retain [their original license](iconos/LICENSE).

The [language flags](banderas) come from [flag-icons](https://github.com/lipis/flag-icons) and use the [MIT license](banderas/LICENSE).
