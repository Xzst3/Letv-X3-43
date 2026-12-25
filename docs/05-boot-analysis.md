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

### 根因（源码对照）

- Aerial 自带屏保（`screensaver_minutes=2`，我们之前设的）到时：`HomeActivity.C()` 创建 `T1` 屏保视图（`T1.f330u = Executors.newSingleThreadExecutor()`），屏保被退出时 `HomeActivity.g()` 调用 `t1.f330u.shutdownNow()` 并移除视图。
- 但 `T1` 里已排队的回调 `M1.run()` 还会执行 → `T1.d()`（`T1.java:446`）调用 `this.f330u.execute(new L(...))` → 线程池已 Terminated → `RejectedExecutionException` 抛到主线程 → 崩溃。
- 触发条件：屏保启动/退出附近有挂起的加载回调（例如进入屏保后马上被某事件打断）。本次在 10:22:06.5 左右有 `Remote: open hidraw device`（遥控器 HID 重连）等事件。
- 这是 Aerial Lite 1.55 自身的竞态 bug，不是系统问题；但导致 **HOME 重启 + 冷启 Aerial 7.5s**，体感“开机后又卡一下”。

### 处理建议

1. **把 Aerial 内部屏保关掉**：`settings.xml` → `screensaver_minutes=0`（设置里选“从不”）。这样不会再创建 `T1`，从根上避开该崩溃；且我们已禁用系统广告屏保、`screen_off_timeout=-2`，并不需要 Aerial 内部定时屏保。
2. 或者在 smali 层修 `T1.d()`：在 `f330u.execute` 外包 `try { } catch (RejectedExecutionException e) { }`（或先判断 `f330u.isShutdown()` 直接 return），但需重签 APK，暂未做。

## 3. 优化候选（按性价比）

| # | 优化 | 预计收益 | 风险/说明 |
|---|---|---|---|
| 1 | `screensaver_minutes=0`（Aerial 内部屏保关闭） | 消除 2 分钟后的崩溃 + HOME 重拉 + 冷启 7.5s | 低，仅改 `settings.xml` 并重启 Aerial |
| 2 | 跳过 appdaemon DaemonActivity：禁用其 HOME 入口（`pm disable com.stv.appdaemon/.ui.DaemonActivity`），并禁用 deskplatform 的 `ExternalJumpActivity`、litemode 的 `HomeActivity`，让 `com.letv.lekids/HomeActivity` 成为唯一 HOME | 省掉 DaemonActivity 启动/转发（本轮 START→Aerial 显示约 4.1s 中约 2s 是 appdaemon 环节） | 中：需确认 HOME 键、boot 广播等；此前实测只禁 4 个 HOME 组件可正常开机（18:06 验证过 boot_completed=1），但“自动进 Aerial”未在最终方案中验证；appdaemon 包本身要保留（其他服务可能依赖） |
| 3 | 清理 `/data/app`：当前约 418MB、20+ 个 APK（含 45MB 百度网盘、51MB letvlive、51MB unityplayer、24MB cibn、10MB leso 等系统更新版与用户应用） | PMS `data` 扫描 7s 是开机最大单段；卸载不用的应用/更新可缩短 | 中：涉及用户应用；系统更新版卸载会回退系统版本（部分可能被 OTA 影响） |
| 4 | 精简开机广播/服务（参考 s50air-aerial 的 36 包清单） | 减少开机后进程/广播竞争 | 中高：**不能禁 `com.stv.helper.service`**（AMS `mTvMasterProxy` 绑定对象，禁了会导致前台应用被判非法被 force-stop）；此前禁 appdaemon/deskplatform/lekids/litemode/bootadmanager 整包会卡开机，只可组件级或非核心包 |
| 5 | 其它 | 有限 | kernel/init 7s、zygote 1.4s 改不动；开机视频已截断；bootanimation 32 帧循环只到 boot 完，无额外耗时 |

## 4. 本轮未做的改动

- 未改 HOME 组件（保持现状：DaemonActivity → Aerial）。
- 未清 `/data/app`。
- 建议优先执行 #1；如需要，我可下一步做 #1 并实测重启对比。
