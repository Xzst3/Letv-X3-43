# Letv X3-43（mstarnapoli / Android 4.3）研究记录

乐视 X3-43 电视（`ro.product.device=mstarnapoli`，Android 4.3，kernel 3.1.10，2019 版系统 `V2202RCN02C080080B07241S / 8.0.080S_0724`）的 root/adb 取得、去广告、换桌面与系统行为分析记录。

> 仅记录自有设备的实验过程与结果，供研究参考。所有修改均有前置备份；仓库不包含分区镜像、签名密钥与厂商专有 APK 的再分发。

## 成果速览

| 项目 | 结果 | 文档 |
|---|---|---|
| 系统无 ADB 入口 → root | `com.waxrain.telnetd`(23456) + **CVE-2013-6282** exploit（ARM `get_user/put_user` 缺陷）→ uid=0 | [docs/02](docs/02-root-adb.md) |
| 持久 root / adb | `persist.letv.debuggable=1` + `persist.adb.tcp.port=5555`；kdm 开机钩子起 2345 全能力 root shell；`/tvservice/su` | [docs/02](docs/02-root-adb.md) |
| 15s 乐融开机广告 | 真身 `/tvconfig/video.ts`，截断为 0 | [docs/03](docs/03-ads-and-ad-screensaver.md) |
| 系统广告屏保 | `com.stv.screenflyter` 4 个入口组件已禁用；`screen_off_timeout=-2`（框架按永不超时处理） | [docs/03](docs/03-ads-and-ad-screensaver.md) / [docs/06](docs/06-screensaver-power-dream.md) |
| 换桌面 Aerial | Aerial Lite 改包名 `com.letv.lekids`（appdaemon 白名单内）+ `Launcher.xml` 锁定，开机进 Aerial | [docs/04](docs/04-launcher-aerial.md) |
| 开机链路分析与优化 | 内核→Aerial 约 20s；已禁用 4 个 HOME 入口跳过 DaemonActivity；钩子置 `service.launcher.boot.ready=1`（BOOT_COMPLETED ~31s）；精简 7 包使 data 扫描 7.0→5.6s；Aerial 自家屏保竞态崩溃为偶发（保留屏保） | [docs/05](docs/05-boot-analysis.md) / [docs/10](docs/10-final-state.md) |
| 最终状态与回滚 | 全部改动清单、重启实测对比、回滚命令；同固件 S50 Air 可复用 | [docs/10](docs/10-final-state.md) |
| 工具与方法 | 自写 ext4/lzop 读取、jadx/apktool、setsid 绕过“秒杀进程”、备份清单 | [docs/08](docs/08-tools-and-methods.md) |

## 仓库结构

```
README.md
docs/
  02-root-adb.md                 无 ADB 入口的经过、CVE-2013-6282 原理与实现、持久化
  03-ads-and-ad-screensaver.md   开机视频、fastplay、screenflyter 广告屏保链路与禁用
  04-launcher-aerial.md          appdaemon 白名单、com.letv.lekids clone、Launcher.xml
  05-boot-analysis.md            本次开机时间线、Aerial 屏保竞态崩溃、优化候选与实测结果
  06-screensaver-power-dream.md  屏幕超时/休眠链路、22:31 黑屏复盘、Aerial 屏保、Dream 方案
  08-tools-and-methods.md        ext4/lzop、telnet 2345、秒杀进程绕过、日志轮转等
  09-timeline-references.md      时间线与参考链接/致谢
  10-final-state.md              2026-12-25 最终状态、实测对比与回滚命令
exploits/                        exploit.c / su.c / kdm_hook.sh（本机实际使用版本）
scripts/                         本次实验用 Python 辅助脚本（注意改 HOST）
legacy/                          RESCUE.md、备份说明.md（原始文档，含设备改动清单与回滚）
```

## 关键结论摘要

1. **8.0.080S 稳定版没有 ADB 调试开关**；系统自带 adb 仅是客户端，adbd 无法从 shell 启动，`service.adb.root` 路线也不成立（adbd 未编 `ALLOW_ADBD_ROOT`，init.rc 无对应触发器）。
2. 先用第三方 telnetd 应用拿到 `u0_a23` shell，再用 **CVE-2013-6282** 内核漏洞拿到完整 root（`CapBnd/CapEff=ffffffffffffffff`）。该漏洞在 ARM 上 `get_user/put_user` 未做地址校验：本仓库 `exploits/exploit.c` 用 `setsockopt(IP_TTL)` 做内核读、`ioctl(FIONREAD)` 做内核写，覆写 `ptmx_fops->fsync` 后触发 `commit_creds(prepare_kernel_cred(0))`。
3. 持久化：`/data/property/persist.letv.debuggable=1` 命中 init.rc 的 adbd 触发器；`persist.adb.tcp.port=5555`；`/data/media/kdmConfig/upgrade/update.sh`（由 `kdmStart.sh` 以 root 执行）启动 2345 telnetd 并自我续期；`/tvservice/su` 给 adb shell 用。
4. 开机广告：`/tvconfig/video.ts` 截断为 0；`/fastplay` 广告配置清理并 `chattr +i`。
5. appdaemon（`StvAppDaemon`）的 `RegisterLoaders` 只认 4 个桌面包名（`com.stv.deskplatform` / `com.letv.lekids` / `com.stv.litemode` / `com.stv.testapp`）。把 Aerial Lite 改包名为 `com.letv.lekids` 并写入 `Launcher.xml` 后，appdaemon 会把它当合法 launcher 启动。
6. 系统广告屏保 `com.stv.screenflyter` 的链路：`screen_off_timeout` 到点 → `SCREEN_OFF` → `LockScreenService` 延迟 500ms 起广告 Activity；另一条 `LetvDreamService` 通道。已禁用 4 个入口组件；`screen_off_timeout=-2` 在框架里等价 `Integer.MAX_VALUE`（永不超时），GlobalSetting 自身也把 -2 作为“关闭”选项。
7. 2026-12-24 22:31 的“黑屏”实为云视听解码器超时（OMX 无输出）后 App 释放 `SCREEN_BRIGHT_WAKE_LOCK`，而最后一次用户操作早已超过 4 分钟 → 屏幕超时立即生效。22:56 的 ShutdownThread 是误注入 `KEYCODE_POWER(26)` 导致的关机（ACTION_SHUTDOWN 拉起乐视支付 ShutDownReceiver）。
8. 本次开机日志分析：zygote 0.0→7.0s、PMS 扫描约 9s（其中 data 扫描 7s，与 `/data/app` 约 418MB 的 APK 有关）、AMS ready 20.1s；appdaemon→Aerial 的 `Displayed` 为 +1.587s；但 **约 2 分钟后 Aerial 自家屏保线程池竞态崩溃**（`RejectedExecutionException at a.T1.d ← a.M1.run`），HOME 被重拉经 DaemonActivity 再冷启 Aerial，耗时 7.5s。该 bug 为偶发竞态（照片加载回调与退出屏保竞态），保留屏保未打补丁。
9. **2026-12-25 优化**：禁用 4 个 HOME 入口组件（`appdaemon/.ui.DaemonActivity`、`deskplatform/.ui.activity.ExternalJumpActivity`、`litemode/HomeActivity`、`guider/.activities.GuideActivity`）→ AMS 直接启动 Aerial；kdm 钩子加 `setprop service.launcher.boot.ready 1` → BOOT_COMPLETED 从 ~90s 提前到 ~31s；卸载更新+整包禁用 7 包（StvLogReport、screenflyter、问题反馈、乐购、万象搜索、酷云TV、多屏看看）→ PMS data 扫描 7.0→5.6s；`video.ts` 试改名无效已改回（0 字节）。同固件 S50 Air 可直接复用本思路。详见 [docs/10-final-state.md](docs/10-final-state.md)。
