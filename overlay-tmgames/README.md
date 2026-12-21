# TM GAMES board overlay (TM OS)

Board-specific files for the `x86_64-tmgames` board (TM GAMES arcade
machines). Everything TM-specific lives here and in
`configs/batocera-x86_64-tmgames.board`; no shared Batocera code is changed.

Contents:

- `fsoverlay/usr/share/arcahit/arcahit.py` — TM ArcaHit, the TM GAMES
  launcher/configurator that assigns each arcade ROM to FBNeo or MAME and
  sets the Neo Geo BIOS (MVS/AES/UniBIOS) per game. TM GAMES code, Python 3
  standard library only.
- `fsoverlay/usr/share/arcahit/dados/gamelist-fbneo.txt` — game database
  from the FBNeo project (finalburnneo/FBNeo `gamelist.txt`, v1.0.0.03),
  used to identify ROMs. Data file only; no ROMs or BIOS files.
- `fsoverlay/usr/bin/arcahit` — launcher wrapper (sets `ARCAHIT_HOME` to
  `/userdata/system/arcahit`, the writable area).
- `fsoverlay/etc/init.d/S30arcahit` — boot service, runs before
  EmulationStation (S31): scans `/userdata/roms`, applies the TM menu
  (`arcahit aplicar-batocera`) and serves the operator configuration page
  on the local network (port 8765). Disable with
  `batocera-settings-set tmgames.arcahit.enabled 0`.
- `fsoverlay/usr/share/batocera/datainit/system/configs/emulationstation/es_settings.cfg`
  — TM menu defaults: kiosk mode with a TM unlock passkey, boots straight
  into the single **TM ARCADE** game list, mame/fbneo/neogeo systems
  hidden, no system tags on game names. The player never sees an emulator.
- `fsoverlay/usr/share/batocera/datainit/system/configs/mame/mame.ini` —
  standalone MAME without info/warning screens (`skip_gameinfo 1`).
- `fsoverlay/usr/share/batocera/splash/` — TM GAMES boot splash.

`arcahit aplicar-batocera` installs the per-system `gamelist.xml` files
(per-game emulator/core), the RetroArch `.opt` BIOS files, the
`custom-TM ARCADE.cfg` collection and the TM `es_settings.cfg` keys,
with dated backups of anything it replaces. `arcahit export-batocera`
only generates the same files under the export folder, without installing.
