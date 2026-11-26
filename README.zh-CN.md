# NTE Tokky-NTE 补丁仓库

[English README](README.md)

面向 **Tokky-NTE v0.4.91**、针对特定 Neverness To Everness 游戏版本的运行时补丁。

仓库内**只包含补丁**，不包含 Tokky-NTE.dll、launcher.exe、游戏文件、分析记录或手册。

## 补丁列表

| 文件夹 | 客户端 / 游戏版本 | 目标 DLL | 状态 |
|---|---|---|---|
| `CN_1.5.8` | CN 1.5.8 | Tokky-NTE v0.4.91 | 可用 |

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
