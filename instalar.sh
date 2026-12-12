#!/usr/bin/env bash
# Instala el selector en cualquier Linux. En Ubuntu y Debian es más fácil usar el .deb.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ $EUID -ne 0 ]]; then
    exec sudo bash "$here/instalar.sh" "$@"
fi
umask 022
app=/usr/lib/selector-grub
case ${1-} in
    --desinstalar)
        if [[ -f /etc/selector-grub/ajustes.json ]]; then
            "$app/configurar_arranque.py" desactivar
        fi
        rm -rf -- "$app"
        rm -f -- /usr/share/applications/selector-grub.desktop /usr/share/polkit-1/actions/org.selectorgrub.policy \
            /usr/share/icons/hicolor/scalable/apps/selector-grub.svg
        printf '%s\n' 'Selector GRUB was uninstalled and the previous boot behavior was restored.'
        exit
        ;;
    '') ;;
    *) printf '%s\n' 'Usage: bash instalar.sh [--desinstalar]' >&2; exit 2 ;;
esac
if command -v apt-get >/dev/null; then
    svg=libqt6svg6
    ! apt-cache show qt6-svg-plugins >/dev/null 2>&1 || svg=qt6-svg-plugins
    apt-get install -y python3-pyqt6 "$svg" pkexec
elif command -v dnf >/dev/null; then
    dnf install -y python3-pyqt6 qt6-qtsvg polkit
elif command -v pacman >/dev/null; then
    pacman -S --needed --noconfirm python-pyqt6 qt6-svg polkit
elif command -v zypper >/dev/null; then
    zypper --non-interactive install python3-PyQt6 qt6-svg-imageformats polkit
else
    printf '%s\n' 'Install PyQt6, Qt 6 SVG support and polkit with your package manager.' >&2
fi
bash "$here/paquetes/copiar.sh"
if [[ -f /etc/systemd/system/selector-grub-menu.service ]]; then
    systemctl restart selector-grub-menu
fi
printf '%s\n' 'Open Choose boot system from your application menu.'
