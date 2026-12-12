# Selector GRUB

¿Tienes Linux y Windows en el mismo ordenador? Con este programa eliges cuál arranca la próxima vez, desde cualquiera de los dos, con un clic.
[Read in English](README.md)

![Ventana para elegir el sistema](capturas/selector.png)

## Qué necesitas

Una partición de datos FAT32 en una unidad interna o externa. Puedes usar una que ya exista o crearla con una herramienta de particionado.

## Instalar

### 1. En Linux

1. Conecta la unidad si es externa.
2. Descarga **selector-grub.deb** de [Releases](https://github.com/jsunyermias/selector-grub/releases/latest) y ábrelo con doble clic para instalarlo.
3. Abre **Elegir opción de arranque** en el menú de aplicaciones, elige la partición y pulsa **Usar esta partición**.

![Ventana para elegir el pendrive](capturas/preparar.png)

### 2. En Windows

1. Descarga **Instalar-SelectorGRUB.exe** de [Releases](https://github.com/jsunyermias/selector-grub/releases/latest) y ábrelo.
2. Si Windows muestra «Windows protegió su PC», pulsa **Más información** y **Ejecutar de todas formas**. Aparece porque el instalador no tiene una firma de pago.

Ya está. Abre **Selector GRUB**, elige un sistema y pulsa **Guardar y reiniciar**. La elección se mantiene hasta que la cambies.

## Preguntas

**¿Y si quito el pendrive?** El ordenador arranca como siempre, con la opción normal de GRUB. Cuando lo vuelvas a conectar, se aplicará lo que tenga guardado.

**¿Toca mis particiones?** No crea, reduce ni formatea ninguna, y no usa la partición EFI. En el pendrive añade una carpeta llamada `selector-grub`.

**No aparece mi pendrive.** Tiene que estar en FAT32. Los que vienen en exFAT o NTFS no sirven. Formatearlo borra su contenido.

**Guardo la elección, pero el ordenador no hace caso.** Algunos ordenadores no encienden los USB a tiempo. Desactiva «Fast Boot» en la BIOS o prueba otro puerto USB.

**No aparece Windows.** El programa muestra lo mismo que el menú de GRUB. Si Windows tampoco sale ahí, primero hay que añadirlo a GRUB.

**Tengo varios Linux.** Instálalo en el Linux cuyo menú de GRUB ves al encender.

**¿Cómo lo quito?** Abre el selector en Linux, abre **Ajustes → Opciones de arranque** y pulsa **Desactivar**, o desinstala el programa. El arranque vuelve a ser el de antes.

## Fedora, Arch y otros Linux

Descarga el código, ábrelo en una terminal y ejecuta `bash instalar.sh`. Para quitarlo, `bash instalar.sh --desinstalar`. Esta vía está menos probada que el `.deb`.

## Idiomas

En **Ajustes → Apariencia** puedes elegir el idioma y el tema. Los dos siguen al sistema por defecto. Si la aplicación no admite ninguno de los idiomas preferidos del sistema, usa el inglés. El tema se puede fijar en **Claro** u **Oscuro**. Al guardar un cambio de idioma, la aplicación se vuelve a abrir automáticamente. En los demás casos, Guardar cierra Ajustes. El instalador de Windows tiene su propio selector de idioma.

## Para desarrollar

- Ventana de prueba en Linux: `python3 selector.py --vista-previa`
- Tests: `python3 -m unittest discover -s tests`, con las utilidades de GRUB instaladas
- Paquete de Linux: `bash paquetes/crear-deb.sh 1.0.0`
- App de Windows: [winui/LEEME.txt](winui/LEEME.txt)

Al subir una etiqueta como `v1.0.0`, GitHub crea los dos instaladores en una versión en borrador.

## Licencia

[GPL-3.0](LICENSE). Los iconos son de [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) y conservan [su licencia](iconos/LICENSE).

Las [banderas de idiomas](banderas) proceden de [flag-icons](https://github.com/lipis/flag-icons) y usan la [licencia MIT](banderas/LICENSE).
