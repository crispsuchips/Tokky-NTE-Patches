# NTE Tokky-NTE Patches

[中文说明](README.zh-CN.md)

Runtime patches for **Tokky-NTE v0.4.91** on specific Neverness To Everness game builds.

This repository contains **only patches**. It does not contain Tokky-NTE.dll, launcher.exe, game files, analysis notes, or manuals.

## Patches

| Folder | Client / build | Target DLL | Status |
|---|---|---|---|
| `CN_1.5.8-CN_1.5.13` | CN 1.5.8 / CN 1.5.13 | Tokky-NTE v0.4.91 | Working |
| `CN_1.5.14` | CN 1.5.14 | Tokky-NTE v0.4.91 | Working |
| `CN_1.6.6` | CN 1.6.6 | Tokky-NTE v0.4.91 | Working |
| `CN_1.6.7` | CN 1.6.7 | Tokky-NTE v0.4.91 | Working |
| `CN_1.6.8` | CN 1.6.8 | Tokky-NTE v0.4.91 | Working |

The 1.5.13 game build kept all four runtime RVAs unchanged, so one folder now
covers both builds. The folder was renamed from `CN_1.5.8`; existing 1.5.8 users
can keep using the same `apply.ps1` / `patch.py`.

The 1.5.14 game build moved `GObjects` and `GWorld` again (`ProcessEvent` and
`FName::ToString` are unchanged), so it has a separate folder. Do not use the
1.5.8-1.5.13 folder on 1.5.14.

The 1.6.6 game build moved all four runtime RVAs again, so it has its own
folder. Do not use older folders on 1.6.6.

The 1.6.7 game build moved all four runtime RVAs again, so it has its own
folder. Do not use older folders on 1.6.7.

The 1.6.8 game build moved `GObjects` and `GWorld` by `+0x1000` (`GNames` moved
with them); `ProcessEvent` and `FName::ToString` are unchanged, so it has its
own folder. Do not use older folders on 1.6.8.

Verified builds:

| Client / build | `HTGame.exe` size | `HTGame.exe` SHA-256 |
|---|---:|---|
| CN 1.5.8 | 282,326,624 | `1DB8EAA498979350127FB051D7DB7F8C1D379A207474FD648E610A3F7BA156BF` |
| CN 1.5.13 | 282,326,624 | `C3D9EECFB1854CB22E83C05AC592786123A06A573E3B73EEA6F3A4DBC7BD0FF3` |
| CN 1.5.14 | 282,329,696 | `8CC26492F4D76A8CF4761EB8B13F853582B5FEB02B86EEACA692A48C1F640657` |
| CN 1.6.6 | 293,760,608 | `36BB523E70265B8994F6E0ED4A2AE62C21E73B8D24866AED25FCBB5409B5BEAC` |
| CN 1.6.7 | 293,757,536 | `053430DE9BB84CBD9356069ACD2C3D0739686DCA90E448A420D673EDAF7EC6D1` |
| CN 1.6.8 | 293,757,024 | `24813BAC1E4CE1EBC3A44078C1611CD89B8166C80D5AEF815B79A9C051EB6886` |

1.5.13 was verified live on 2026-11-27: patch-site counts 15 / 2 / 1 / 1,
`stage=9 processevent_hook_installed`, and a live `world/level/pc/pawn` chain.
The `CN_1.5.8-CN_1.5.13` patch accepts either of the first two fingerprints above.

1.5.14 was verified live on 2026-12-04: patch-site counts 15 / 2 / 1 / 1,
`stage=9 processevent_hook_installed`, and a live `world/level/pc/pawn` chain.
The 1.5.14 patch accepts only the 1.5.14 fingerprint above.

1.6.6 was verified live on 2026-12-17: patch-site counts 15 / 2 / 1 / 1,
`stage=9 processevent_hook_installed`, and a live `world/level/pc/pawn` chain.
The 1.6.6 patch accepts only the 1.6.6 fingerprint above.

1.6.7 was verified live on 2026-12-19: patch-site counts 15 / 2 / 1 / 1,
`stage=9 processevent_hook_installed`, and a live `world/level/pc/pawn` chain.
The 1.6.7 patch accepts only the 1.6.7 fingerprint above.

1.6.8 was verified live on 2026-12-19: patch-site counts 15 / 2 / 1 / 1,
`stage=9 processevent_hook_installed`, and a live `world/level/pc/pawn` chain.
The 1.6.8 patch accepts only the 1.6.8 fingerprint above.

The 1.6.7 and 1.6.8 patches also repair the KillAura GObjects scan after the
player chain goes live. In both builds the old `Damage` / `FixedDamageValue` modifier lookup finds
nothing (GameplayEffect CDOs now carry `Executions` at `+0x258`, first
execution `DamageExecutionCalculation`), so KillAura reports `damage_ges=0`
and never fires. The patch redirects the scan predicate to that new layout in
memory; `--no-killaura` skips this repair.

The 1.6.7 and 1.6.8 patches also retarget the WalkSpeed feature's 8 pawn speed fields:
the game moved them by `+0x58` (`pawn+0x20D8..0x2168 / 0x21A4` ->
`pawn+0x2130..0x21C0 / 0x21FC`). Without this, Speed Hack only scaled
`CharMoveComp` ground fields and the pawn speed settings (used while jumping /
in the air) were written to zeroed old offsets. `--no-walkspeed` skips it.

## What you must provide

- Your own legally installed Neverness To Everness client for the patch folder.
  The patch does not need the game files, but the game must be running.
- `Tokky-NTE.dll` **v0.4.91**:
  - size: `14,045,696` bytes
  - SHA-256: `01154B3E31E2BA5798725396E648B66AF7EFBE8C3B9D11E607738097D2EE0E15`
- `launcher.exe` / injector from your own copy.
- Windows x64 and Python 3.8+.
- Administrator PowerShell (the patch writes to the game process memory).

The patch script does **not** modify `Tokky-NTE.dll` on disk. It waits for the DLL to finish initialization (`stage=1`), patches the manually-mapped image in the running `HTGame.exe`, and verifies the player chain.

## Usage

1. Run `launcher.exe` (the injector).
2. Before clicking Start Game in the official launcher, open an Administrator PowerShell in the patch folder and run:

   ```powershell
   .\apply.ps1 -Tokky "C:\path\to\Tokky-NTE.dll"
   ```

   `apply.ps1` and `patch.py` must stay in the same folder.

   The script waits for `HTGame.exe`, waits for Tokky `stage=1`, applies the patch,
   and then waits for `world/level/pc/pawn` to become nonzero.

3. Click Start Game in the official launcher and start the game as usual.
4. Enter the world and wait for `OK: player chain is live`.
5. After a few seconds, press **Insert** to open the menu.

Optional game build check:

```powershell
.\apply.ps1 -Tokky "C:\path\to\Tokky-NTE.dll" -GameExe "C:\path\to\HTGame.exe"
```

## Notes

- The fixed order is: `launcher.exe` -> `apply.ps1` -> Start Game. The script waits for
  `HTGame.exe`, so you do not need to time it around a loading screen.
- Do not run it on an already-patched process; it will report unexpected site counts and stop.
- If the game updates, do not reuse this folder. Add a new patch folder for the new game build.
- If the patch reports unexpected counts, the game or Tokky version does not match this folder.
