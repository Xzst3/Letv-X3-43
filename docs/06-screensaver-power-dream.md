# 06 屏幕超时、休眠、Aerial 屏保与 Dream 方案

## 1. 屏幕超时 / 休眠链路（2019 framework · services.jar 实证）

- 设置键：`Settings.System.screen_off_timeout`；GlobalSetting 的“屏保时间”选项与取值：
  - `关闭 = -2`，`4分钟 = 240000`，`8分钟 = 480000`，`12分钟 = 720000`（`res/values/arrays.xml`：`screen_saver_inters` / `screen_timeout_values`）
  - 开机时 GlobalSetting `GlobalReceiver`（BOOT_COMPLETED）若 `0 < 值 <= 720000` 会发 `com.letv.action.SCREEN_SAVER_ON`（拉 screenflyter 的 LockScreenService）
  - GlobalSetting `b.h.L()`：仅当值为 `-1` 或 `2147483647` 时改回 240000；**-2 不会被重置**
- `PowerManagerService.getScreenOffTimeoutLocked()`：
  ```java
  int timeout = this.mScreenOffTimeoutSetting;
  if (timeout < 0) { timeout = Integer.MAX_VALUE; }   // 负数 = 永不超时
  ```
  （另有 `mbx.timeout.enable` 属性为 false 时直接返回 MAX；`sys.screensaver.enable` 控制是否检查该属性）
- `updateUserActivitySummaryLocked()` 以 `mLastUserActivityTime + screenOffTimeout` 计算超时；`isBeingKeptAwakeLocked()` 看 `mStayOn`、`mProximityPositive`、`mWakeLockSummary & 32`、`mUserActivitySummary & 3`。
  - `SCREEN_BRIGHT_WAKE_LOCK`（flags=6）、`SCREEN_DIM_WAKE_LOCK`(10)、`FULL_WAKE_LOCK`(26) 会置 `mWakeLockSummary |= 32` → 阻止休眠。
- `updateWakefulnessLocked()`：到点若 `shouldNapAtBedTimeLocked()`（`Settings.Secure.screensaver_activate_on_sleep` 或 dock 条件）→ `napNoUpdateLocked()`（mWakefulness=NAPPING → Dream）；否则 `goToSleepNoUpdateLocked(time, 2)` → 日志 `Going to sleep due to screen timeout...`。

### 已做的设置：`screen_off_timeout = -2`（关闭自动熄屏/休眠）

```
settings put system screen_off_timeout -2
# 验证：settings get system screen_off_timeout → -2
#       dumpsys power: mScreenOffTimeoutSetting=-2, mUserActivitySummary=0x1
```
回退：`settings put system screen_off_timeout 240000`。

## 2. 2026-12-24 22:31 “黑屏”事件复盘

现场：云视听小电视（`com.xiaodianshi.tv.yst`）前台、用户睡着后电视黑屏。查得 `mWakefulness=Asleep`、`mScreenOn=false`。旧日志（`/data/Logs/Log.1/logcat.log.1`）：

| 时间 | 日志 |
|---|---|
| 22:31:02.383 | `OMXCodec: [OMX.MS.AVC.Decoder] Timed out waiting for output buffers: 0/4`（解码器超时） |
| 22:31:03.835 | `mstplayer: [AVP] buffer status ...` |
| **22:31:04.339** | **`PowerManagerService: Going to sleep due to screen timeout...`** |
| 22:31:07.563 | `am_pause_activity: com.xiaodianshi.tv.yst/.videodetail.VideoPlayActivity`（睡后暂停） |

- 机理：云视听播放/暂停时通过 `WindowManager` 持 `SCREEN_BRIGHT_WAKE_LOCK`（`WorkSource{10006}`，uid 10006 即该 App），4 分钟超时被压住；22:31:02 解码器异常后该锁被撤，而最后一次用户操作早已超过 4 分钟（`mLastUserActivityTime` 距今很久）→ 超时条件瞬间满足，2 秒内就睡。**不是从暂停算 4 分钟。**
- 之后系统处于 Asleep 但 CPU 仍被部分 wakelock/root 通道撑着，所以 adb/telnet 还能连；用户按返回键不能唤醒（这台机只认电源键）。
- **22:56 的 ShutdownThread**：是误注入 `KEYCODE_POWER(26)` 造成：`PowerManagerService$2.run → ShutdownThread.shutdown` → `Waking up from sleep...` → `ACTION_SHUTDOWN` 拉起 `com.le.lepay.tv/.ShutdownReceiver`、`letvlive/UpgradeService`（与云视听无关）。教训：不要注入 KEYCODE_POWER。
- 复盘后设置 `screen_off_timeout=-2`，此路径不再自动休眠。

## 3. Aerial 自带屏保

- 位置：`HomeActivity` 内部方法 `C()` 创建 `T1` 视图（`a.T1`，`FrameLayout`），加入根布局、隐藏主页 `F0`、`getWindow().addFlags(128)`(KEEP_SCREEN_ON)，并 `setKeepScreenOn(true)`。
- 启动入口（全部在 HomeActivity 内，Manifest 只有它一个组件，无导出接口）：
  1. `HomeActivity.dispatchKeyEvent`：主页第一行按返回键且 `back_starts_screensaver`(默认 true) → `C()`
  2. `RunnableC0033i0` case 5（`HomeActivity.v()` 的定时器 `M`）：条件 `f840q && f828e==null && screensaver_minutes>0` → 延时 `screensaver_minutes*60000`，若 `Settings.System.screen_saver_timeout>0` 则取 `min(该值, max(30000, screen_saver_timeout-15000))`；同时首页有 `I1`(PIN/Unlock/Verify/Create) 弹层时跳过
  3. `C0029h0.java:96`：设置页“立即开始”
- 生命周期：`onPause()` 置 `f840q=false` 并 `removeCallbacks(M)` → **别的 App 前台时绝不会进 Aerial 屏保**；`onResume()` 重新 `v()` 计时；`dispatchKeyEvent` 每次按键都 `v()` 重置计时。
- 配置：`settings.xml` 的 `screensaver_minutes` 默认 5，可选 `[2,5,10,20,0(从不)]`；当前设为 2。
- 已知 bug：见 `05-boot-analysis.md` §2 —— 屏保退出时 `HomeActivity.g()` 调 `t1.f330u.shutdownNow()`，若照片加载回调此时尚未完成，随后 `M1.run → T1.d → f330u.execute` 抛 `RejectedExecutionException` 崩溃。**属偶发竞态**（仅照片加载在途且恰好被打断时触发），平时屏保正常；**保留 Aerial 屏保，不禁用**（`screensaver_minutes=2` 不变）。根治可 smali 修 `T1.d()` 加 shutdown 判断/异常捕获。

## 4. Android Dream（Daydream）方案分析（未实施）

- 2019 framework 里有完整 Dream：`PowerManagerService` 监听 `Settings.Secure.screensaver_enabled` / `screensaver_activate_on_sleep`；`shouldNapAtBedTimeLocked()` → `napNoUpdateLocked()` → `updateDreamLocked()` → `DreamManagerService` 读 `Settings.Secure.screensaver_components`（第 223 行）→ `DreamController` 绑定 `android.service.dreams.DreamService`。
- 当前设备：`screensaver_components=com.google.android.deskclock/com.android.deskclock.Screensaver`，`screensaver_enabled=1`，`screensaver_activate_on_sleep` 未启用（因此到点走 goToSleep 而不是 Dream）。
- 第三方普通 App 可实现 `DreamService`（系统按需 `bindService`，不依赖常驻进程）；开启方式：
  ```
  settings put secure screensaver_enabled 1
  settings put secure screensaver_activate_on_sleep 1
  settings put secure screensaver_components <pkg>/<DreamService全类名>
  settings put system screen_off_timeout 240000   # 必须恢复超时，-2 永不 bedtime 不会 nap
  ```
- 想复用 Aerial 屏保的 A 方案（曾讨论后放弃）：在 Aerial clone 里加一个 `DreamService`（`onCreate` 启动 `HomeActivity` 带 extra 后 `finish()`），并给 `HomeActivity.onResume/onNewIntent` 打补丁检测 extra 立刻调 `C()`。
  - 否决原因：屏保实际是“HomeActivity 在前台显示屏保视图”，退出后落在 Aerial 主页，**无法回到原来的 App**（如云视听）。
  - 真正“退出回原 App”要用 Dream 窗口自己渲染（独立 DreamService App，重写视觉效果），工作量大，未做。
- 相关源码/实验：`rom/dev2019/services_jadx`（2019 services.jar 反编译）、`rom/dev2019/ss_jadx`（StvScreenSaver 反编译）、`launcher/aerial_jadx`（Aerial 反编译）。
- 2026-12-25 补充：`com.stv.screenflyter` 已整包禁用并卸载更新版；Aerial 自带屏保保留（`screensaver_minutes=2`），其偶发竞态崩溃报告整理在本地 `Aerial-screensaver-crash-report.md`（未打补丁）。
