<div align="center">

<img src="data/broupdate.svg" alt="BroUpdate icon" width="96" height="96">

<h1>BroUpdate</h1>

<p><strong>A clean, modern system updater for Debian and Xfce.</strong><br>
See what's waiting, spot security fixes, and update in one click.</p>

<p>
<img src="https://img.shields.io/badge/Debian%20%2F%20Xfce-0f766e?style=flat-square&logo=debian&logoColor=white" alt="Debian / Xfce">
<img src="https://img.shields.io/badge/Python%203%20%C2%B7%20GTK%204-6d28d9?style=flat-square&logo=python&logoColor=white" alt="Python 3 · GTK 4">
<a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-0ea5e9?style=flat-square" alt="License: MIT"></a>
<img src="https://img.shields.io/badge/by-Tux%20Bros-334155?style=flat-square" alt="Tux Bros">
</p>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/dark.png" alt="BroUpdate with updates ready" width="360"><br>
      <b>Updates ready</b> · security badges &amp; toggles
    </td>
    <td align="center" width="50%">
      <img src="screenshots/up-to-date.png" alt="BroUpdate when the system is up to date" width="360"><br>
      <b>Up to date</b> · clean status &amp; sync check
    </td>
  </tr>
</table>

</div>

## Highlights

- **Clear overview** — every pending package update in one tidy list.
- **Security first** — security updates are badged so they stand out.
- **Pick what to install** — simple toggles per update.
- **One-click refresh** — sync package lists and check again anytime.
- **Native look** — GTK 4 / libadwaita, fits right into Xfce.

## Quick start

Download `broupdate_1.0.0_all.deb` from the [latest release](https://github.com/tuxbros/broupdate/releases/latest), then:

```sh
sudo apt install ./broupdate_1.0.0_all.deb
```

Launch **BroUpdate** from the applications menu or run `broupdate`.

<details>
<summary><b>Requirements / Build from source</b></summary>

Requires Debian 13 (or newer) with Python 3, GTK 4 and libadwaita (`python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`).

```sh
git clone https://github.com/tuxbros/broupdate.git
cd broupdate
./build.sh
python3 -m pytest tests
```

The package is written to `build/`.

</details>

---

<div align="center">MIT License · © 2026 Tux Bros</div>
