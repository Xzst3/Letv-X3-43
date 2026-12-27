# 05 开机链路分析与优化（2026-12-25 实测）

日志来源：本次开机 `/data/Logs/Log.0/logcat.log`、`logcat -d -b events`（此前启动的日志在轮转目录 `Log.1/logcat.log.*`）。设备时钟开机时为 1970，约 1 分钟后 NTP 跳到 2026-12-25 10:21 左右，下面用 `boot_progress_*` 的 **uptime 毫秒** 为准。

## 1. 启动时间线（kernel 起算）

| uptime(ms) | 事件 |
|---|---|
| 0 | 内核启动 |
| 7011 | `boot_progress_start`（zygote 启动） |
| 7721 → 9166 | `preload_start` → `preload_end`（zygote 预加载 1.4s） |
| 9493 | `boot_progress_system_run`（system_server） |
| 9804 | `pms_start` |
| 10171 → 11409 → 18406 → 18833 | `pms_system_scan_start` → `pms_data_scan_start` → `pms_scan_end` → `pms_ready`（**扫描共 ~9s，其中 data 扫描 ~7s**） |
| 20149 | `boot_progress_ams_ready` |
| 21800 | `boot_progress_enable_screen`（亮屏） |

应用层（墙钟，08:00 为 NTP 校准前）：
- `08:00:12.512` AMS `START u0 {MAIN/HOME pkg=com.stv.appdaemon cmp=.../DaemonActivity} from pid 0`
- `08:00:14.016` `DaemonActivity oncreate` → `DaemonHandler: init Launcher App, launcherSet = com.letv.lekids` → `otaUpdate false` → `No update or rebootcheck, jump to Launcher`
- `08:00:14.500` `START u0 {HOME cmp=com.letv.lekids/app.orchard.tv.lite.HomeActivity} from pid 1872`
- `08:00:16.620` `ActivityManager: Displayed com.letv.lekids/app.orchard.tv.lite.HomeActivity: +1s587ms (total +4s95ms)`
- 结论：**kernel → Aerial 可见 ≈ 20~24s**（其中 7s 内核/init + 9s PMS 扫描 + 其它 system_server 启动）。

## 2. 发现的异常：开机约 2 分钟后 Aerial 崩溃，HOME 重拉 + 7.5s

时间线（NTP 校准后墙钟）：
- `10:22:06.980` pid 2022（Aerial）`dalvikvm: thread exiting with uncaught exception`
- `10:22:06.984` `FATAL EXCEPTION: main`
  ```
  java.util.concurrent.RejectedExecutionException: Task a.L@... rejected from
    java.util.concurrent.ThreadPoolExecutor@...[Terminated, pool size = 0, active threads = 0, queued tasks = 0, completed tasks = 1]
    at a.T1.d(T1.java:31)
    at a.M1.run(M1.java:8)
  ```
- `10:22:06.992` `ActivityManager: Force finishing activity com.letv.lekids/app.orchard.tv.lite.HomeActivity` / `am_finish_activity: [... crashed]`
- `10:22:07.500` AMS 从 pid 0 再次 START `com.stv.appdaemon/.ui.DaemonActivity`
- `10:22:07.712` appdaemon 再次 START `com.letv.lekids/...HomeActivity`
- `10:22:12.860` `Displayed com.stv.appdaemon/.ui.DaemonActivity: +5s355ms`
- `10:22:15.400` `Displayed com.letv.lekids/...HomeActivity: +7s542ms (total +686ms)`（新进程 pid 2333，冷启动）

### 根因（源码对照，偶发竞态）

- Aerial 自带屏保（`screensaver_minutes=2`）到时 `HomeActivity.C()` 创建 `T1` 屏保；照片屏保下 `T1.d()` 把照片加载任务 `L(...,8)` 提交到单线程池 `f330u`；加载完成后 `T1.a()` 在 `f313c` Handler 上 `postDelayed(new M1(t1,1), 18000L)`（失败兜底 1000ms）。
- 退出屏保时 `HomeActivity.g()` 做 `t1.f313c.removeCallbacksAndMessages(null)` + `t1.f330u.shutdownNow()`；但如果**照片加载回调正好在清理之后完成**，它仍会 `postDelayed(M1)`；18s/1s 后 `M1.run()` → `T1.d()` → `f330u.execute(...)`，线程池已 Terminated → `RejectedExecutionException` 抛主线程 → HomeActivity 崩溃。
- 触发条件苛刻：屏保为照片模式（本机壁纸跟随 → Photos）、且退出时恰有照片加载在途（或空图重试）。所以**只是偶发**，平时屏保正常。本次恰逢 10:22:06.5 遥控器 HID 重连等事件在屏保启动后很快打断，命中竞态。
- 这是 Aerial Lite 1.55 自身的竞态 bug，不是系统问题；导致这一次 **HOME 重启 + 冷启 Aerial 7.5s**。**保留 Aerial 屏保，不禁用**（`screensaver_minutes=2` 保持不变）。若日后要根治：smali 里给 `T1.d()` 加 `if (f330u.isShutdown()) return;` 或 catch `RejectedExecutionException`（需重签，未做）。

## 3. 优化候选（按性价比）

| # | 优化 | 预计收益 | 风险/说明 |
|---|---|---|---|
| 1 | 跳过 appdaemon DaemonActivity：禁用其 HOME 入口（`pm disable com.stv.appdaemon/.ui.DaemonActivity`），并禁用 deskplatform 的 `ExternalJumpActivity`、litemode 的 `HomeActivity`，让 `com.letv.lekids/HomeActivity` 成为唯一 HOME | 省掉 DaemonActivity 启动/转发（本轮 START→Aerial 显示约 4.1s 中约 2s 是 appdaemon 环节） | 中：需确认 HOME 键、boot 广播等；此前实测只禁 4 个 HOME 组件可正常开机（18:06 验证过 boot_completed=1），但“自动进 Aerial”未在最终方案中验证；appdaemon 包本身要保留（其他服务可能依赖） |
| 2 | 清理 `/data/app`：当前约 418MB、20+ 个 APK（含 45MB 百度网盘、51MB letvlive、51MB unityplayer、24MB cibn、10MB leso 等系统更新版与用户应用） | PMS `data` 扫描 7s 是开机最大单段；卸载不用的应用/更新可缩短 | 中：涉及用户应用；系统更新版卸载会回退系统版本（部分可能被 OTA 影响） |
| 3 | 精简开机广播/服务（参照常见精简清单） | 减少开机后进程/广播竞争 | 中高：**不能禁 `com.stv.helper.service`**（AMS `mTvMasterProxy` 绑定对象，禁了会导致前台应用被判非法被 force-stop）；此前禁 appdaemon/deskplatform/lekids/litemode/bootadmanager 整包会卡开机，只可组件级或非核心包 |
| 4 | 其它 | 有限 | kernel/init 7s、zygote 1.4s 改不动；开机视频已截断；bootanimation 32 帧循环只到 boot 完，无额外耗时 |

## 4. 本阶段结论（截至 2026-12-25 上午）

- 当时未改 HOME 组件（保持 DaemonActivity → Aerial），未清 `/data/app`。
- Aerial 内部屏保保持开启（`screensaver_minutes=2`，不禁用）。
- 后续优化见 §5。

## 5. 2026-12-25 优化实施与重启实测

> ⚠ **2026-12-27 更正**：本节第 1 项中禁用的 `com.stv.appdaemon/.ui.DaemonActivity` 已恢复启用（物理主页键写死经 `DesktopManagerService.startDockOrHome → createLauncherIntent() → com.stv.appdaemon/.ui.DaemonActivity`），并设 `Settings.Secure.device_guided=1`（否则两个 HOME 候选会弹选择器）。最终开机链路为 `AMS → DaemonActivity → appdaemon → Aerial`（比跳过约多 0.8–1.5s）。下文“直接 Displayed（无 DaemonActivity）”为 12-25 历史结果。详见 [11-signalhelper-and-homekey.md](11-signalhelper-and-homekey.md)。

已实施：
1. 禁用 4 个 HOME 入口组件（appdaemon `DaemonActivity`、deskplatform `ExternalJumpActivity`、litemode `HomeActivity`、guider `GuideActivity`）→ AMS 直接启动 Aerial（详见 04 §6；⚠ 12-27 已恢复 `DaemonActivity`，仅 3 个保持禁用，见 docs/11）
2. kdm 钩子加 `setprop service.launcher.boot.ready 1`（详见 02 §4.2）
3. 卸载更新 + 整包禁用 7 个包（reportlog / screenflyter / feedback / le.lepay.tv / letv.leso / kuyun.common.androidtv / smartControl；详见 03 §4）
4. 试删 `/tvconfig/video.ts`（改名 video.ts.bak）：tvos 仍打印 `AdvertPlayerFinished start bootanimation`，阶段不变；已改回 `video.ts`（内容仍 0 字节）

重启实测对比：

| 指标 | 优化前(12-25 上午) | 优化后(12-25) |
|---|---|---|
| boot_progress_start (zygote) | 7011 ms | 7761 ms |
| PMS system 扫描 | 10171→11409 ms | 10908→12187 ms |
| **PMS data 扫描耗时** | **~7.0 s** | **~5.6 s** |
| pms_ready | 18833 ms | 18288 ms |
| ams_ready | 20149 ms | 19607 ms |
| enable_screen | 21800 ms | 20754 ms |
| 进入 Aerial | DaemonActivity 中转（START 12.512→jump 14.500→Displayed 16.620，+1s587ms） | **直接 Displayed +2s780ms（无 DaemonActivity）** |
| BOOT_COMPLETED | ~90 s（靠 `MSG_BOOT_COMPLETE_MAX` 强制） | **systemReady 后 ~31 s**（14:21:08.936 首次 `sendBootCompleted false` → 14:21:40.294 `launcher boot 1, true` → 14:21:40.410 广播） |

- 7 包禁用后日志无异常；Aerial 屏保竞态崩溃未再出现（偶发）
- 最终状态与回滚见 `10-final-state.md`
