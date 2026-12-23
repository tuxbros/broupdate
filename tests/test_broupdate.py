"""Unit tests for BroUpdate."""

from __future__ import annotations

import gzip
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

SRC_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src", "broupdate"))

loader = importlib.machinery.SourceFileLoader("broupdate_mod", SRC_PATH)
spec = importlib.util.spec_from_loader("broupdate_mod", loader)
broupdate = importlib.util.module_from_spec(spec)
sys.modules["broupdate_mod"] = broupdate
loader.exec_module(broupdate)


SAMPLE_UPGRADABLE = """Listing...
firefox/trixie-security 134.0-1~deb13u1 amd64 [upgradable from: 133.0.3-1~deb13u1]
linux-image-amd64/trixie-updates 6.12.10-1 amd64 [upgradable from: 6.12.9-1]
firmware-linux-free/trixie 20241210-1 all [upgradable from: 20240909-1]
mesa-vulkan-drivers/trixie 24.3.1-1 amd64 [upgradable from: 24.2.8-1]
malformed line that should be ignored
"""

SAMPLE_CACHE_SHOW = """Package: firefox
Version: 134.0-1~deb13u1
Size: 12687769
Description: Mozilla Firefox web browser

Package: linux-image-amd64
Version: 6.12.10-1
Size: 5033164
Description: Linux for 64-bit PCs (meta-package)

Package: mesa-vulkan-drivers
Version: 24.3.1-1
Size: 1572864
Description: Mesa Vulkan graphics drivers
"""

SAMPLE_HISTORY = """Start-Date: 2026-12-17  21:30:40
Commandline: apt-get upgrade -y
Upgrade: mesa-va-drivers:amd64 (24.2.7-1, 24.2.8-1), libdrm2:amd64 (2.4.122-1, 2.4.123-1)
End-Date: 2026-12-17  21:30:58

Start-Date: 2026-12-20  17:59:00
Commandline: apt-get install -y -qq gir1.2-gtk-3.0
Requested-By: box (1000)
Install: gir1.2-freedesktop:amd64 (1.84.0-1, automatic), gir1.2-gtk-3.0:amd64 (3.24.49-3)
End-Date: 2026-12-20  17:59:01

Start-Date: 2026-12-21  08:15:10
Commandline: apt remove old-pkg
Remove: old-pkg:amd64 (1.0-1)
End-Date: 2026-12-21  08:15:12
"""


class TestAptParsing(unittest.TestCase):
    def test_parse_upgradable_and_classify(self) -> None:
        updates = broupdate.parse_apt_upgradable(SAMPLE_UPGRADABLE)
        self.assertEqual(len(updates), 4)
        by_name = {u.name: u for u in updates}

        self.assertEqual(by_name["firefox"].old_version, "133.0.3-1~deb13u1")
        self.assertEqual(by_name["firefox"].new_version, "134.0-1~deb13u1")
        self.assertEqual(by_name["firefox"].category, "Security")

        self.assertEqual(by_name["linux-image-amd64"].category, "Kernel")
        self.assertEqual(by_name["firmware-linux-free"].category, "Kernel")
        self.assertEqual(by_name["mesa-vulkan-drivers"].category, "System")

    def test_enrich_metadata_and_sort(self) -> None:
        updates = broupdate.parse_apt_upgradable(SAMPLE_UPGRADABLE)
        enriched = broupdate.enrich_updates_with_metadata(updates, SAMPLE_CACHE_SHOW)
        # Security first, then Kernel, then System
        self.assertEqual(enriched[0].name, "firefox")
        self.assertEqual(enriched[0].size_bytes, 12687769)
        self.assertEqual(enriched[1].category, "Kernel")
        self.assertEqual(enriched[2].category, "Kernel")
        self.assertEqual(enriched[3].name, "mesa-vulkan-drivers")
        self.assertEqual(enriched[3].size_bytes, 1572864)

    def test_empty_upgradable_does_not_crash(self) -> None:
        self.assertEqual(broupdate.parse_apt_upgradable(""), [])
        self.assertEqual(broupdate.parse_apt_upgradable("Listing...\n"), [])

    def test_format_size(self) -> None:
        self.assertEqual(broupdate.format_size(0), "")
        self.assertEqual(broupdate.format_size(512), "512 B")
        self.assertEqual(broupdate.format_size(1536), "1.5 KB")
        self.assertEqual(broupdate.format_size(int(12.1 * 1024 * 1024)), "12.1 MB")


class TestHistoryParsing(unittest.TestCase):
    def test_parse_history_reverse_chronological(self) -> None:
        entries = broupdate.parse_apt_history_text(SAMPLE_HISTORY)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].action, "Remove")
        self.assertEqual(entries[0].packages, ("old-pkg",))
        self.assertEqual(entries[1].action, "Install")
        self.assertEqual(entries[1].packages, ("gir1.2-freedesktop", "gir1.2-gtk-3.0"))
        self.assertEqual(entries[2].action, "Upgrade")
        self.assertEqual(entries[2].packages, ("mesa-va-drivers", "libdrm2"))

    def test_read_apt_history_with_gz_rotated(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "history.log"), "w", encoding="utf-8") as fh:
                fh.write(SAMPLE_HISTORY)
            older = (
                "Start-Date: 2026-12-01  10:00:00\n"
                "Commandline: apt-get upgrade\n"
                "Upgrade: curl:amd64 (8.10.0-1, 8.11.0-1)\n"
                "End-Date: 2026-12-01  10:00:05\n"
            )
            with gzip.open(os.path.join(tmpdir, "history.log.1.gz"), "wt", encoding="utf-8") as fh:
                fh.write(older)

            entries = broupdate.read_apt_history(log_dir=tmpdir, max_entries=10)
            self.assertEqual(len(entries), 4)
            self.assertEqual(entries[-1].packages, ("curl",))


class TestCommandBuilders(unittest.TestCase):
    def test_upgrade_all_command(self) -> None:
        cmd = broupdate.build_upgrade_command(
            ["firefox", "linux-image-amd64"],
            ["firefox", "linux-image-amd64"],
        )
        self.assertEqual(cmd[0], "pkexec")
        self.assertIn("DEBIAN_FRONTEND=noninteractive", cmd)
        self.assertIn("upgrade", cmd)
        self.assertNotIn("--only-upgrade", cmd)
        self.assertNotIn("autoremove", " ".join(cmd))

    def test_upgrade_subset_command(self) -> None:
        cmd = broupdate.build_upgrade_command(
            ["firefox", "linux-image-amd64", "mesa-vulkan-drivers"],
            ["firefox", "mesa-vulkan-drivers"],
        )
        self.assertEqual(cmd[0], "pkexec")
        self.assertIn("install", cmd)
        self.assertIn("--only-upgrade", cmd)
        self.assertIn("firefox", cmd)
        self.assertIn("mesa-vulkan-drivers", cmd)
        self.assertNotIn("linux-image-amd64", cmd)
        self.assertNotIn("autoremove", " ".join(cmd))

    def test_upgrade_empty_raises(self) -> None:
        with self.assertRaises(ValueError):
            broupdate.build_upgrade_command(["firefox"], [])

    def test_refresh_command(self) -> None:
        cmd = broupdate.build_refresh_command()
        self.assertEqual(cmd, ["pkexec", "apt-get", "update"])
        self.assertNotIn("autoremove", " ".join(cmd))


class TestGtkPreviewSmoke(unittest.TestCase):
    def test_gtk4_libadwaita_preview_window(self) -> None:
        try:
            import gi

            gi.require_version("Gtk", "4.0")
            gi.require_version("Adw", "1")
            from gi.repository import Adw, Gtk  # noqa: F401
        except (ImportError, ValueError):
            self.skipTest("GTK4 / libadwaita GIR bindings not installed")

        script = (
            "import importlib.machinery, importlib.util, sys, os\n"
            "os.environ['GSK_RENDERER'] = 'cairo'\n"
            f"loader = importlib.machinery.SourceFileLoader('broupdate_mod', {SRC_PATH!r})\n"
            "spec = importlib.util.spec_from_loader('broupdate_mod', loader)\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "sys.modules['broupdate_mod'] = mod\n"
            "loader.exec_module(mod)\n"
            "from gi.repository import GLib\n"
            "app = mod.create_app(preview=True)\n"
            "def check_and_quit():\n"
            "    win = app.props.active_window\n"
            "    assert win is not None, 'window not created'\n"
            "    assert len(win.updates) == 3, f'expected 3 preview updates, got {len(win.updates)}'\n"
            "    assert win.update_btn.get_label() == 'Update All'\n"
            "    win.view_stack.set_visible_child_name('history')\n"
            "    assert win.view_stack.get_visible_child_name() == 'history'\n"
            "    app.quit()\n"
            "    return False\n"
            "GLib.timeout_add(350, check_and_quit)\n"
            "raise SystemExit(app.run(None))\n"
        )
        proc = subprocess.run(
            ["xvfb-run", "-a", sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}")


if __name__ == "__main__":
    unittest.main()
