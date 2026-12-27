# 11 2026-12-27：信号源崩溃修复（SignalHelper）与主页键恢复（DaemonActivity）

> 本文修正 [docs/04](04-launcher-aerial.md) §6、[docs/05](05-boot-analysis.md)、[docs/10](10-final-state.md) 中“禁用 4 个 HOME 入口 / 跳过 DaemonActivity”在 2026-12-27 后的最终状态。

## 1. 问题一：按信号源键点选后“SignalSourceManager 已停止运行”

现象：X3-43 在 Aerial 桌面下按遥控器“信号源”键能出源列表，点选任一信号源后提示“SignalSourceManager 已停止运行”。

日志（logcat）：
```text
E/AndroidRuntime: FATAL EXCEPTION: main
E/AndroidRuntime: java.lang.RuntimeException: Unable to resume activity {com.stv.signalsourcemanager/com.stv.signalsourcemanager.MainActivity}: java.lang.NullPointerException
E/AndroidRuntime: Caused by: java.lang.NullPointerException
E/AndroidRuntime:   at com.stv.signalsourcemanager.SourceBase.enableSignalDesktop(SourceBase.java:1300)
E/AndroidRuntime:   at com.stv.signalsourcemanager.MainActivity.onResume(MainActivity.java:338)
```

原因：Aerial 桌面不调用 `letv.desktop.DesktopManager.setEnabledDesktopTags()`；重启后 `DesktopManagerService.mEnabledDesktopTags = null`。SSM 的 `SourceBase.enableSignalDesktop()` 直接 `for (String tag : getEnabledDesktopTags())` 未判空 → NPE → SSM 启动即崩。（S50 Air 上因为自制信号源桌面启动时设了 `{"signal"}` 所以不崩。）

修复：新增独立应用 **`com.stv.signalhelper`**（“信号源”，不注册 HOME，只做辅助）：
- `BootReceiver`（`BOOT_COMPLETED`）与 `SourcePickerActivity.onCreate` 都反射调用：
  `DesktopManager.get().setEnabledDesktopTags(new String[]{"none"})` + `setCurrentDesktopScreen("none")`
  - 返回非 null 数组、且不含 `signal`：`enableSignalDesktop()` 遍历后返回 false，不 NPE；
  - `isEnableDesktop()==false` → SSM `onKeyDown(BACK)` 走 `if (!isEnableDesktop()) finish()` → 在信号源画面按返回直接回上一个桌面（Aerial），不弹原生源列表。
- `SourcePickerActivity`（“信号源”图标，可在 Aerial 应用列表点开）：用 `DesktopManager.getSupportInput()` 动态取本机支持的信号源（失败回退 8 项静态列表：HDMI 1/2/3、模拟电视、数字电视、AV、分量、VGA）；选中后 `startActivity(SSM MainActivity, extraPort=所选源, NEW_TASK)` 并 `finish()` 自己 → 进入对应信号源；BACK 直接回 Aerial 桌面。
- APK：`s50air_work/out/SignalHelper-com.stv.signalhelper-v1.1.apk`（22,936 B，md5 `b43c92678c30dcf9fe63a890b5a3f124`，versionCode 2 / 1.1，带 mdpi/hdpi/xhdpi/xxhdpi 图标）；源码 `s50air_work/signalhelper/`。
- 实测（X3-43）：打开选择页日志 `SignalHelper: desktop tags set to [none]`；拉起 SSM `extraPort=HDMI 3` 无 FATAL、焦点 SSM；按 BACK 回 `com.letv.lekids/app.orchard.tv.lite.HomeActivity`；用户实测遥控器信号源列表点选正常。
- 备注：`{"none"}` 由开机 `BOOT_COMPLETED`（~30s）或打开“信号源”应用时设置；刚开机几十秒内立刻按信号源键存在极小时间窗仍为 null。

## 2. 问题二：按遥控器物理主页键没反应

现象：X3-43 在任意界面（如轻投接收页）按主页键无反应，焦点不变。

日志：
```text
W/ContextImpl: Calling a method in the system process without a qualified user: android.app.ContextImpl.startActivity:964 letv.desktop.DesktopManagerService.startActivity:906 letv.desktop.DesktopManagerService.startDockOrHome:949 letv.desktop.DesktopManager.startDockOrHome:758 com.android.internal.policy.impl.PhoneWindowManager.startDockOrHome:6086
I/WindowManager: getLauncherPackageName:com.stv.appdaemon
W/DesktopManagerService: Error while switching to desktop.
W/DesktopManagerService: java.lang.NullPointerException
  at com.android.server.am.ActivityStack.startActivityLocked(ActivityStack.java:2656)
  at letv.desktop.DesktopManagerService.startActivity(...)
  at letv.desktop.DesktopManagerService.startDockOrHome(...)
  at com.android.internal.policy.impl.PhoneWindowManager.startDockOrHome(...)
```

原因：该固件的物理主页键不走通用 HOME intent，而是：
`PhoneWindowManager.launchHomeFromHotKey → startDockOrHome → DesktopManager.startDockOrHome → DesktopManagerService.startDockOrHome → createLauncherIntent()`；
`createLauncherIntent()` 中 `setPackage(getLauncherPackageName("com.stv.launcher", NEW_LAUNCHER_PKG_NAME="com.stv.appdaemon"))` → `com.stv.appdaemon`，唯一 HOME 组件是 `com.stv.appdaemon/.ui.DaemonActivity`。
12-25 为省 ~1s 禁用了 `DaemonActivity`：当时 X3-43 `device_guided=0`，AMS 开机通用 HOME 只剩 Aerial，所以开机正常、`am start -a MAIN -c HOME` 也正常；但**物理主页键**解析不到 DaemonActivity → NPE 被 `DesktopManagerService` catch → 没反应。当时只测了通用 HOME，没测物理主页键，漏掉了。（S50 Air 上 `device_guided=1`，禁 DaemonActivity 直接卡 logo，所以那边一直保持启用。）

恢复（2026-12-27，X3-43）：
```sh
pm enable com.stv.appdaemon/.ui.DaemonActivity
settings put secure device_guided 1
```
- `device_guided=1` 目的：让 AMS `startHomeActivityLocked` 也把开机 HOME intent `setPackage("com.stv.appdaemon")` 限定到 appdaemon；否则 `device_guided=0` 下 DaemonActivity + Aerial 两个 HOME 候选、且 `preferred-activities` 为空 → 实测 `am start -a MAIN -c HOME` 会弹 `ResolverActivity` 选择器。
- 实测主页键：日志链 `DaemonActivity → LauncherManager.getLauncherIntent(com.letv.lekids → app.orchard.tv.lite.HomeActivity) → Aerial`，正常回到 Aerial；不再出现 `Error while switching to desktop`。
- 结论：不再“跳过 DaemonActivity 中转”；开机链路恢复为 `AMS → appdaemon DaemonActivity → Launcher.xml(com.letv.lekids) → Aerial`（约多 0.8–1.5s，可接受）。
- 其余 3 个 HOME 组件仍保持禁用：`com.stv.deskplatform/.ui.activity.ExternalJumpActivity`、`com.stv.litemode/com.stv.litehome.activity.HomeActivity`、`com.stv.guider/.activities.GuideActivity`（不影响该链路）。
- 回滚（不建议）：`settings put secure device_guided 0; pm disable com.stv.appdaemon/.ui.DaemonActivity`（会恢复主页键失效）。

## 3. 修正后的 X3-43 最终状态（相对 docs/10 的变化）

| 项 | 12-25 记录 | 12-27 修正后 |
|---|---|---|
| HOME 组件 | 禁用 4 个（含 DaemonActivity） | 禁用 3 个；`com.stv.appdaemon/.ui.DaemonActivity` **启用** |
| device_guided | 0（未改） | **1** |
| 开机路径 | AMS 直接 Aerial（跳过 DaemonActivity） | AMS → DaemonActivity → appdaemon → Aerial |
| 主页键 | （未测物理键，实际失效） | 正常回 Aerial |
| 信号源 | 点选报 SignalSourceManager 已停止运行 | 正常切源；BACK 直接回 Aerial |
| 新增包 | — | `com.stv.signalhelper` v1.1（修 SSM NPE + 信号源选择入口） |
| 其它 | root/adb/kdm 钩子/钩子 boot.ready=1/su/去广告/screenflyter 禁用/screen_off_timeout=-2/7 包禁用/Launcher.xml 锁定 | 不变 |

- 待办：重启一次确认开机路径（AMS → DaemonActivity → Aerial）与主页键正常。
