#!/usr/bin/env bash
# Crea el .deb: bash paquetes/crear-deb.sh 1.0.0 [carpeta de salida]
set -euo pipefail
umask 022
version=${1:?Indica la versión, por ejemplo 1.0.0}
output=${2:-.}
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
chmod 755 -- "$stage"
bash "$here/copiar.sh" "$stage"
install -d -m 755 -- "$stage/DEBIAN" "$stage/usr/share/doc/selector-grub"
[[ ! -f "$here/../LICENSE" ]] || install -m 644 -- "$here/../LICENSE" "$stage/usr/share/doc/selector-grub/copyright"
cat > "$stage/DEBIAN/control" <<EOF
Package: selector-grub
Version: $version
Architecture: all
Maintainer: jsunyermias <jsunyermias@users.noreply.github.com>
Section: admin
Priority: optional
Homepage: https://github.com/jsunyermias/selector-grub
Depends: python3 (>= 3.9), python3-pyqt6, qt6-svg-plugins | libqt6svg6, pkexec | policykit-1, grub-common, util-linux, mount
Recommends: qt6-translations-l10n
Description: Choose which system starts next
 Choose the next GRUB boot entry from Linux or Windows. The selector stores
 the choice on a USB drive that stays plugged in.
EOF
cat > "$stage/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = remove ] && [ -f /etc/selector-grub/ajustes.json ]; then
    /usr/lib/selector-grub/configurar_arranque.py desactivar
fi
find /usr/lib/selector-grub -name __pycache__ -type d -prune -exec rm -rf {} + || true
EOF
cat > "$stage/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = configure ] && [ -f /etc/systemd/system/selector-grub-menu.service ] && [ -d /run/systemd/system ]; then
    systemctl restart selector-grub-menu || true
fi
EOF
chmod 755 -- "$stage/DEBIAN/prerm" "$stage/DEBIAN/postinst"
dpkg-deb --root-owner-group --build "$stage" "$output/selector-grub_${version}_all.deb"
