import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from almacen import data_volumes
from compartido import MARKER_CONTENT, MARKER_NAME
from datos import FolderStore


ESP = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
DATA = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"


def part(uuid, parttype=DATA, fstype="vfat", mountpoints=(None,)):
    return {"path": "/dev/x", "type": "part", "fstype": fstype, "uuid": uuid, "parttype": parttype, "mountpoints": list(mountpoints)}


class VolumesTest(unittest.TestCase):
    def test_nunca_ofrece_una_particion_efi(self):
        disks = [
            {"path": "/dev/sda", "type": "disk", "fstype": None, "children": [
                part("AAAA-0001", ESP), part("AAAA-0002", "0xef"), part("AAAA-0003", mountpoints=["/boot/efi"]),
            ]},
            {"path": "/dev/sdb", "type": "disk", "fstype": None, "tran": "usb", "hotplug": True, "children": [part("BBBB-0001", ESP)]},
        ]
        self.assertEqual(data_volumes(disks), [])

    def test_ofrece_primero_los_pendrives_y_descarta_otros_formatos(self):
        disks = [
            {"path": "/dev/sda", "type": "disk", "fstype": None, "children": [part("AAAA-0001"), part("1234567890", fstype="ntfs")]},
            {"path": "/dev/sdb", "type": "disk", "fstype": None, "tran": "usb", "model": "Cruzer", "children": [part("bbbb-0001", "0xc")]},
            {"path": "/dev/sdc", "type": "disk", "fstype": "vfat", "uuid": "CCCC-0001", "tran": "usb"},
        ]
        found = data_volumes(disks)
        self.assertEqual([item["uuid"] for item in found], ["BBBB-0001", "CCCC-0001", "AAAA-0001"])
        self.assertEqual([item["external"] for item in found], [True, True, False])
        self.assertEqual(found[0]["model"], "Cruzer")


class FolderStoreTest(unittest.TestCase):
    def test_encuentra_la_carpeta_del_pendrive_y_guarda(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / "selector-grub"
            folder.mkdir()
            (folder / MARKER_NAME).write_text(MARKER_CONTENT + "\n")
            (folder / "menuentries.txt").write_text("id=a\ntitle=A\nos=Linux\n")
            store = FolderStore(Path(root))
            self.assertEqual(store.load(), ("id=a\ntitle=A\nos=Linux\n", ""))
            store.save("a")
            self.assertEqual(store.load()[1], "a")
            self.assertEqual((folder / "selector-grub.env").stat().st_size, 1024)


if __name__ == "__main__":
    unittest.main()
