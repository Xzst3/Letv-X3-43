# 09 时间线与参考

## 时间线（2026-12-23 → 12-25）

- **12-23**：确认设备信息；系统无 ADB 入口；用 `com.waxrain.telnetd`（23456）拿 u0_a23 shell；编译并运行 CVE-2013-6282 exploit 取得 uid=0（全能力）；`persist.letv.debuggable=1`、`persist.adb.tcp.port=5555` 使 adb 开机自启；kdm 钩子（`/data/media/kdmConfig/upgrade/update.sh` + `/tvservice/kdm_hook.sh`）提供 2345 全能力 root 并自我续期；`/tvservice/su`。
- **12-24 上午**：备份 12 个分区 + system（709.75MB）到 PC/设备；`/tvconfig/video.ts` 截断去掉 15s 乐融广告；`/fastplay` 清理；卸载 `com.waxrain.telnetd`；整理 `RESCUE.md` 与 `备份说明.md`。
- **12-24 下午**：研究换桌面。发现 appdaemon `RegisterLoaders` 白名单（deskplatform/lekids/litemode/testapp）；用户改包名生成 Aerial clone `com.letv.lekids`；卸载 lekids 更新版、改名 `/system/app/LeKids.apk → .bak`、装 clone、卸载旧 Aerial；写 `Launcher.xml`（launcher/bootlauncher = com.letv.lekids，chattr +i）；`settings.xml` 开大时钟（large_clock=true）；重启验证开机进 Aerial。
- **12-24 晚**：分析系统广告屏保 `com.stv.screenflyter`（screen_off_timeout → SCREEN_OFF → LockScreenService → MainActivity；LetvDreamService 通道；GlobalSetting SCREEN_SAVER_ON）；禁用其 4 个组件；`screensaver_minutes=2`。
- **12-24 22:31 / 22:56**：黑屏复现；查旧日志定位 22:31:04 `Going to sleep due to screen timeout`（云视听解码器超时丢 wakelock 引起）；22:56 的 ShutdownThread 实为误注入 KEYCODE_POWER；随后 `screen_off_timeout=-2`。
- **12-24 深夜**：分析 Dream（Daydream）方案与 Aerial 复用可行性（放弃 A 方案：退出屏保不能回原 App）；更新 `RESCUE.md`/`备份说明.md`。
- **12-25**：开机日志分析：`boot_progress` 时间线（kernel→Aerial ≈20s，PMS data 扫描 7s）；发现 Aerial 自家屏保偶发 `RejectedExecutionException` 竞态崩溃致使 HOME 重拉 + 冷启 7.5s；保留 Aerial 屏保（不禁用）；整理本仓库并推送。
- **12-27（后续修复）**：X3-43 安装独立应用 `com.stv.signalhelper` v1.1（设 `DesktopManager` 标签 `{"none"}`，修 SSM `enableSignalDesktop()` 对 null 数组 NPE 导致的“SignalSourceManager 已停止运行”；带“信号源”入口选源；BACK 直接回 Aerial）；恢复 `com.stv.appdaemon/.ui.DaemonActivity` 并设 `device_guided=1` 修物理主页键（HOME 键写死走 `DesktopManagerService.startDockOrHome → createLauncherIntent() → com.stv.appdaemon`；12-25 跳过中转时漏测物理键）。详见 docs/11。
- **12-25（优化与收尾）**：禁用 4 个 HOME 入口（含 guider）+ 钩子加 `service.launcher.boot.ready=1` + 卸载更新并禁用 7 包（StvLogReport / screenflyter / 问题反馈 / 乐购 / 万象搜索 / 酷云TV / 多屏看看）；试改名 video.ts 无效果已改回；重启实测无 DaemonActivity、data 扫描 7.0→5.6s、BOOT_COMPLETED ~31s；整理最终状态文档；同固件 S50 Air 可直接复用。

## 关键文件（本机，未全部入仓库）

- `backup/`：709.75MB 分区备份 + `备份说明.md`
- `rom/`：`ext4.py` `lzop.py` `extract_*.py` `daemon_src/` `dev2019/`（2019 APK/JAR 反编译） `scan_saver.py`
- `launcher/`：`aerial-lite.apk`、`aerial_jadx/`、`aerial_smali/`、`QuietTV*.apk`
- `dump/`、`hook/`、`su3/`、`keys/`（签名密钥，**不入库**）

## 参考与致谢

- CVE-2013-6282 exploit：`timwr/cve-2013-6282`（基于 `fi01/libput_user_exploit`）
- Aerial Lite 上游：`aerial.qust.me` / GitHub Releases

## 免责

本仓库仅记录对自有设备的实验；涉及 root/内核 exploit/系统分区修改，操作有风险（变砖/数据丢失/失去保修）。请勿在未经授权的设备上使用。
