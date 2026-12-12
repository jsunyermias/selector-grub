"""Instala el vigilante con el gestor de servicios que usa el Linux actual."""

from pathlib import Path
from shutil import which

from almacen import command


NAME = "selector-grub-menu"
WRAPPER = "/usr/lib/selector-grub/vigilar"
INIT = ("auto", "systemd", "openrc", "runit", "sysv", "cron")


def active_runit_directory(explicit=None):
    candidates = [Path(explicit)] if explicit else [Path("/var/service"), Path("/run/runit/service"), Path("/etc/runit/runsvdir/current")]
    return next((path for path in candidates if path.is_dir()), None)


def detect(explicit, runit_directory=None):
    if explicit != "auto":
        return explicit
    name = Path("/proc/1/comm").read_text(encoding="utf-8").strip()
    if name == "systemd" and which("systemctl"):
        return "systemd"
    if Path("/run/openrc/softlevel").exists() and which("rc-update"):
        return "openrc"
    if which("sv") and active_runit_directory(runit_directory):
        return "runit"
    if name in {"init", "sysvinit"} and which("update-rc.d") and which("start-stop-daemon"):
        return "sysv"
    if which("crontab"):
        return "cron"
    raise ValueError("No se detectó un gestor compatible. Indica --init o ejecuta vigilar_menu.py --una-vez desde el inicio de tu distro.")


def definition(init):
    if init == "systemd":
        return f"""[Unit]
Description=Publica las opciones del GRUB principal
After=local-fs.target

[Service]
Type=simple
ExecStart={WRAPPER}
Restart=on-failure

[Install]
WantedBy=multi-user.target
"""
    if init == "openrc":
        return f"""#!{which("openrc-run") or "/sbin/openrc-run"}
description="Publica las opciones del GRUB principal"
command="{WRAPPER}"
command_background=true
pidfile="/run/{NAME}.pid"
depend() {{ need localmount; }}
"""
    if init == "sysv":
        return f"""#!/bin/sh
### BEGIN INIT INFO
# Provides:          {NAME}
# Required-Start:    $local_fs
# Required-Stop:     $local_fs
# Default-Start:     2 3 4 5
# Default-Stop:      0 1 6
# Short-Description: Publica las opciones del GRUB principal
### END INIT INFO
pidfile=/run/{NAME}.pid
case "$1" in
    start)
        start-stop-daemon --start --oknodo --background --make-pidfile --pidfile "$pidfile" --startas {WRAPPER}
        ;;
    stop)
        start-stop-daemon --stop --oknodo --retry TERM/10 --pidfile "$pidfile" --remove-pidfile
        ;;
    restart)
        "$0" stop && "$0" start
        ;;
    *) exit 2 ;;
esac
"""
    if init == "runit":
        return f"#!/bin/sh\nexec {WRAPPER}\n"
    raise ValueError(f"Gestor sin definición de servicio: {init}")


def prerequisites(init, runit_directory=None):
    required = {
        "systemd": ("systemctl",), "openrc": ("rc-update", "rc-service"),
        "runit": ("sv",), "sysv": ("update-rc.d", "start-stop-daemon"), "cron": ("crontab",),
    }
    missing = [tool for tool in required[init] if not which(tool)]
    if missing:
        raise ValueError(f"Faltan las herramientas de {init}: {', '.join(missing)}.")
    if init == "runit" and active_runit_directory(runit_directory) is None:
        raise ValueError("Indica el directorio supervisado con --directorio-runit.")
    if init == "cron":
        for path in Path("/proc").glob("[0-9]*/comm"):
            try:
                if path.read_text(encoding="utf-8").strip() in {"cron", "crond"}:
                    return
            except OSError:
                continue
        raise ValueError("Inicia cron o crond antes de instalar el trigger con --init cron.")


def enable(init, write, runit_directory=None):
    if init == "systemd":
        unit = Path(f"/etc/systemd/system/{NAME}.service")
        write(unit, definition(init), 0o644)
        command("systemctl", "daemon-reload")
        command("systemctl", "enable", NAME)
        command("systemctl", "restart", NAME)
    elif init == "openrc":
        write(Path("/etc/init.d") / NAME, definition(init), 0o755)
        command("rc-update", "add", NAME, "default")
        command("rc-service", NAME, "restart")
    elif init == "sysv":
        service = Path("/etc/init.d") / NAME
        write(service, definition(init), 0o755)
        command("update-rc.d", NAME, "defaults")
        command(service, "restart")
    elif init == "runit":
        service = Path("/etc/sv") / NAME
        link = active_runit_directory(runit_directory) / NAME
        if link.is_symlink() and link.resolve() != service:
            raise ValueError(f"{link} apunta a otro servicio.")
        if link.exists() and not link.is_symlink():
            raise ValueError(f"{link} existe y no es un enlace al servicio.")
        write(service / "run", definition(init), 0o755)
        if not link.is_symlink():
            link.symlink_to(service, target_is_directory=True)
        # runsvdir detecta la nueva entrada en su siguiente ciclo.
    else:
        old = command("crontab", "-l", statuses=(0, 1))
        marker = "# selector-grub-menu"
        lines = [line for line in old.splitlines() if not line.rstrip().endswith(marker)]
        lines.append(f"* * * * * {WRAPPER} --una-vez {marker}")
        command("crontab", "-", input_text="\n".join(lines) + "\n")


def disable(init, runit_directory=None):
    if init == "systemd":
        command("systemctl", "disable", "--now", NAME, statuses=(0, 1, 5))
        Path(f"/etc/systemd/system/{NAME}.service").unlink(missing_ok=True)
        command("systemctl", "daemon-reload")
    elif init == "openrc":
        command("rc-service", NAME, "stop", statuses=(0, 1))
        command("rc-update", "del", NAME, "default", statuses=(0, 1))
        (Path("/etc/init.d") / NAME).unlink(missing_ok=True)
    elif init == "sysv":
        service = Path("/etc/init.d") / NAME
        if service.exists():
            command(service, "stop", statuses=(0, 1))
            service.unlink()
        command("update-rc.d", NAME, "remove")
    elif init == "runit":
        service = Path("/etc/sv") / NAME
        directory = active_runit_directory(runit_directory)
        if directory and (directory / NAME).is_symlink():
            command("sv", "down", NAME, statuses=(0, 1))
            (directory / NAME).unlink()
        (service / "run").unlink(missing_ok=True)
    else:
        old = command("crontab", "-l", statuses=(0, 1))
        lines = [line for line in old.splitlines() if not line.rstrip().endswith("# selector-grub-menu")]
        command("crontab", "-", input_text="".join(line + "\n" for line in lines))
