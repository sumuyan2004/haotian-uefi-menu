# haotian-uefi-menu

小米 15 Pro（`haotian` / `2410DPN6CC` / SM8750）的 **UEFI 启动菜单** GitHub Actions 云编译仓库。

参考 `7Night-kqx/uefi-dada` 的 `.github/workflows/active_devices.yml`（`ubuntu-24.04` 免费云编译），并在编译前自动从 `qqraise/haotian-ios26-port`（`work/ios26-stabilize`）套用 `haotian` 已验证的板级参数（`1440×3200`、内存图、`haotian.dtb`、72 字节 `UsbConfigDxe.depex`、`OplusProject.inf` 等），同时配置 `BootManagerMenuApp` 为默认/兜底交互式启动菜单。

## 云编译选项（Actions → Build haotian UEFI Boot Menu → Run workflow）

| 参数 | 默认 | 说明 |
| :--- | :--- | :--- |
| `build_mode` | `RELEASE` | 推荐 `RELEASE`（比 `DEBUG` 省出大量 `FVMAIN` 空间） |
| `force_menu` | `true` | 开机直接进入 `BootManagerMenuApp` 启动菜单（无需卡 3 秒按音量加） |
| `menu_on_no_os` | `true` | 找不到系统时自动回到启动菜单（不再 10 秒后关机） |
| `usb_host_only` | `false` | 测试外接 USB 硬盘启动时可设为 `true`，移除 `UsbfnDwc3Dxe` 避免抢占 DWC3 控制器 |
| `keep_trace` | `false` | 调试时可设为 `true` 保留 `UefiTraceDxe` 日志落盘 |

## 实机测试（零刷写）

从 GitHub Actions Artifact 下载 `Mu-haotian-menu.img` 并校验 `SHA256SUMS`，在 Fastboot 模式下运行：

```powershell
.\adb\fastboot.exe boot .\uefi\Mu-haotian-menu.img
```

### 菜单按键（`PmicKeysDxe`）

- **音量 +**：向上移动（`SCAN_UP`）
- **音量 -**：向下移动（`SCAN_DOWN`）
- **电源键**：确认（`Enter`）
- **按住音量 - 再按电源键**：返回（`SCAN_ESC`）

随时想回到 Android：**长按电源键强制重启**即可。
