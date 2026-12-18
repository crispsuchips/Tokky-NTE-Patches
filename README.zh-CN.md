# NTE Tokky-NTE 补丁仓库

[English README](README.md)

面向 **Tokky-NTE v0.4.91**、针对特定 Neverness To Everness 游戏版本的运行时补丁。

仓库内**只包含补丁**，不包含 Tokky-NTE.dll、launcher.exe、游戏文件、分析记录或手册。

## 补丁列表

| 文件夹 | 客户端 / 游戏版本 | 目标 DLL | 状态 |
|---|---|---|---|
| `CN_1.5.8-CN_1.5.13` | CN 1.5.8 / CN 1.5.13 | Tokky-NTE v0.4.91 | 可用 |
| `CN_1.5.14` | CN 1.5.14 | Tokky-NTE v0.4.91 | 可用 |
| `CN_1.6.6` | CN 1.6.6 | Tokky-NTE v0.4.91 | 可用 |
| `CN_1.6.7` | CN 1.6.7 | Tokky-NTE v0.4.91 | 可用 |
| `CN_1.6.8` | CN 1.6.8 | Tokky-NTE v0.4.91 | 可用 |

1.5.13 游戏构建的四个运行时 RVA 与 1.5.8 完全一致，因此合并为一个补丁文件夹。
该文件夹由 `CN_1.5.8` 更名而来；1.5.8 用户继续使用同一个 `apply.ps1` / `patch.py` 即可。

1.5.14 游戏构建再次移动了 `GObjects` 与 `GWorld`（`ProcessEvent` 与
`FName::ToString` 未变），因此单独建立补丁文件夹。不要在 1.5.14 上使用
1.5.8-1.5.13 文件夹。

1.6.6 游戏构建再次移动了全部四个运行时 RVA，因此单独建立补丁文件夹。
不要在 1.6.6 上使用旧文件夹。

1.6.7 游戏构建再次移动了全部四个运行时 RVA，因此单独建立补丁文件夹。
不要在 1.6.7 上使用旧文件夹。

1.6.8 游戏构建把 `GObjects` 和 `GWorld` 后移了 `+0x1000`（`GNames` 一并移动）；
`ProcessEvent` 与 `FName::ToString` 未变，因此单独建立补丁文件夹。
不要在 1.6.8 上使用旧文件夹。

已验证构建：

| 客户端 / 版本 | `HTGame.exe` 大小 | `HTGame.exe` SHA-256 |
|---|---:|---|
| CN 1.5.8 | 282,326,624 | `1DB8EAA498979350127FB051D7DB7F8C1D379A207474FD648E610A3F7BA156BF` |
| CN 1.5.13 | 282,326,624 | `C3D9EECFB1854CB22E83C05AC592786123A06A573E3B73EEA6F3A4DBC7BD0FF3` |
| CN 1.5.14 | 282,329,696 | `8CC26492F4D76A8CF4761EB8B13F853582B5FEB02B86EEACA692A48C1F640657` |
| CN 1.6.6 | 293,760,608 | `36BB523E70265B8994F6E0ED4A2AE62C21E73B8D24866AED25FCBB5409B5BEAC` |
| CN 1.6.7 | 293,757,536 | `053430DE9BB84CBD9356069ACD2C3D0739686DCA90E448A420D673EDAF7EC6D1` |
| CN 1.6.8 | 293,757,024 | `24813BAC1E4CE1EBC3A44078C1611CD89B8166C80D5AEF815B79A9C051EB6886` |

1.5.13 已于 2026-11-27 实测：补丁点数量 15 / 2 / 1 / 1，
`stage=9 processevent_hook_installed`，且 `world/level/pc/pawn` 玩家链实时非零。
`CN_1.5.8-CN_1.5.13` 补丁接受上表前两个指纹。

1.5.14 已于 2026-12-04 实测：补丁点数量 15 / 2 / 1 / 1，
`stage=9 processevent_hook_installed`，且 `world/level/pc/pawn` 玩家链实时非零。
1.5.14 补丁只接受上表中的 1.5.14 指纹。

1.6.6 已于 2026-12-17 实测：补丁点数量 15 / 2 / 1 / 1，
`stage=9 processevent_hook_installed`，且 `world/level/pc/pawn` 玩家链实时非零。
1.6.6 补丁只接受上表中的 1.6.6 指纹。

1.6.7 已于 2026-12-19 实测：补丁点数量 15 / 2 / 1 / 1，
`stage=9 processevent_hook_installed`，且 `world/level/pc/pawn` 玩家链实时非零。
1.6.7 补丁只接受上表中的 1.6.7 指纹。

1.6.8 已于 2026-12-19 实测：补丁点数量 15 / 2 / 1 / 1，
`stage=9 processevent_hook_installed`，且 `world/level/pc/pawn` 玩家链实时非零。
1.6.8 补丁只接受上表中的 1.6.8 指纹。

1.6.7 与 1.6.8 补丁还会在玩家链建立后修复 KillAura 的 GObjects 扫描。该版本的
GameplayEffect CDO 把 `Executions` 放在 `+0x258`（首个执行类为
`DamageExecutionCalculation`），旧的 `Damage` / `FixedDamageValue` 修饰符
查找匹配不到任何对象，KillAura 因此一直显示 `damage_ges=0` 而不触发。
补丁只在内存中把扫描谓词改到新布局；`--no-killaura` 可跳过该修复。

1.6.7 与 1.6.8 补丁同时重定向 WalkSpeed 功能使用的 8 个 pawn 速度字段：游戏把这一组
字段整体后移了 `+0x58`（`pawn+0x20D8..0x2168 / 0x21A4` →
`pawn+0x2130..0x21C0 / 0x21FC`）。不修时 Speed Hack 只作用于
`CharMoveComp` 的地面字段，落在旧偏移（值为 0）上的空中/跳跃速度设置乘 5.6
仍是 0，因此跳起后加速不生效。`--no-walkspeed` 可跳过该修复。

## 需要自行准备

- 对应版本的 Neverness To Everness 客户端。
  补丁不需要游戏文件，但游戏必须正在运行。
- `Tokky-NTE.dll` **v0.4.91**：
  - 大小：`14,045,696` 字节
  - SHA-256：`01154B3E31E2BA5798725396E648B66AF7EFBE8C3B9D11E607738097D2EE0E15`
- `launcher.exe` / 注入器（使用你已有的副本）。
- Windows x64 和 Python 3.8+。
- 管理员 PowerShell（补丁会写入游戏进程内存）。

补丁脚本**不会修改磁盘上的 `Tokky-NTE.dll`**。它会等待 DLL 完成初始化
（`stage=1`），修改正在运行的 `HTGame.exe` 中手动映射的 Tokky 镜像，并验证玩家链。

## 使用方法

1. 运行 `launcher.exe`（注入器）。
2. 先不要点击官方启动器的“开始游戏”；在补丁文件夹中打开管理员 PowerShell，运行：

   ```powershell
   .\apply.ps1 -Tokky "C:\path\to\Tokky-NTE.dll"
   ```

   `apply.ps1` 和 `patch.py` 必须放在同一个文件夹。

   脚本会依次等待 `HTGame.exe`、Tokky `stage=1`，应用补丁，然后等待
   `world/level/pc/pawn` 非零。

3. 点击官方启动器的“开始游戏”，正常启动游戏。
4. 进入大世界，等待输出 `OK: player chain is live`。
5. 等几秒后按 **Insert** 打开菜单。

可选的游戏版本校验：

```powershell
.\apply.ps1 -Tokky "C:\path\to\Tokky-NTE.dll" -GameExe "C:\path\to\HTGame.exe"
```

## 注意

- 固定顺序：`launcher.exe` -> `apply.ps1` -> 官方启动器“开始游戏”。
  脚本会等待 `HTGame.exe`，不需要卡“加载中”这个时间点。
- 不要在已经打过补丁的进程上重复运行；补丁点数量不匹配时脚本会停止。
- 游戏更新后不要复用旧文件夹；为新的游戏版本新增一个补丁文件夹。
- 如果补丁报告数量不匹配，说明游戏或 Tokky 版本与该文件夹不一致。
