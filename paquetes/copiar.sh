#!/usr/bin/env bash
# Copia los archivos del programa. Lo usan instalar.sh y crear-deb.sh.
set -euo pipefail
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
root=${1-}
app="$root/usr/lib/selector-grub"
install -d -m 755 -- "$app/iconos" "$app/locales" "$app/banderas"
for module in selector personalizacion marco ajustes datos apariencia estilos localizacion preferencias_app compartido almacen generador_menuentries adaptadores_inicio; do
    install -m 644 -- "$source_dir/$module.py" "$app/"
done
for program in elegir_arranque configurar_arranque vigilar_menu; do
    install -m 755 -- "$source_dir/$program.py" "$app/"
done
ln -sfn vigilar_menu.py "$app/vigilar"
install -m 644 -- "$source_dir"/iconos/* "$app/iconos/"
install -m 644 -- "$source_dir"/locales/*.json "$app/locales/"
install -m 644 -- "$source_dir"/banderas/*.png "$source_dir/banderas/LICENSE" "$app/banderas/"
install -D -m 644 -- "$source_dir/paquetes/selector-grub.desktop" "$root/usr/share/applications/selector-grub.desktop"
install -D -m 644 -- "$source_dir/paquetes/org.selectorgrub.policy" "$root/usr/share/polkit-1/actions/org.selectorgrub.policy"
install -D -m 644 -- "$source_dir/iconos/selector.svg" "$root/usr/share/icons/hicolor/scalable/apps/selector-grub.svg"
