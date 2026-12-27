# 04 换桌面：Aerial（改包名 com.letv.lekids）

## 1. 关键机制：appdaemon 的白名单

反编译 2019 系统 `StvAppDaemon.apk`（`com.stv.appdaemon`，v1.2.1.015，vc 2019060618）：

- `com.stv.appdaemon.state.RegisterLoaders` 硬编码允许的 launcher 包名：
  ```java
  registryTypePackages.add(Constants.DefaultLauncherPackage); // com.stv.deskplatform
  registryTypePackages.add("com.letv.lekids");
  registryTypePackages.add(Constants.litemodeAppPackageName); // com.stv.litemode
  registryTypePackages.add("com.stv.testapp");
  ```
- `LauncherManager.getLauncherPackageName()`：读取 `Launcher.xml` 的 `launcher`，若不在白名单 → 强制 `setLauncher(DefaultLauncherPackage)` 并重置为 deskplatform。
- 因此改 `Launcher.xml` 指向 Aerial 原包名 `app.orchard.tv.lite` 会被每次开机重置；**改包名成 `com.letv.lekids`** 即可进入白名单。
- 另两个白名单名字可备用：`com.stv.litemode`（原系统有）、`com.stv.testapp`（未安装空位）。

## 2. 原亲子应用（com.letv.lekids）的处理

原系统装了两份：
- `/system/app/LeKids.apk`（v3.2.5，15,849,073 B，system）
- `/data/app/com.letv.lekids-2.apk`（v5.7.8.1，46.6MB，UPDATED_SYSTEM_APP 更新版，实际生效）

步骤（全部实测）：
1. 备份更新版到 `/data/local/backup/lekids_update_5.7.8.1.apk`（md5 `02846aec37adbe2c36227e463a446f7d`）
2. `pm uninstall com.letv.lekids` → Success（移除 /data 更新版）
3. remount /system rw，`mv /system/app/LeKids.apk /system/app/LeKids.apk.bak`，恢复 ro（**唯一一处 /system 写入**）
4. 重启（让 PMS 丢掉旧包记录；实测重启后 `dumpsys package com.letv.lekids` 无记录）
5. `pm install -r /data/local/tmp/aerial-lite_clone.apk` → Success
6. `pm uninstall app.orchard.tv.lite`（卸载旧 Aerial）

## 3. Aerial clone

- 来源：Aerial Lite 1.55（`app.orchard.tv.lite`，minSdk 14，target 34），由用户改包名 `com.letv.lekids` 并签名为 `aerial-lite_clone.apk`（**只改 manifest package，类名仍是 `app.orchard.tv.lite.*`**；MainActivity 是 `app.orchard.tv.lite.HomeActivity`）。
- 界面结构（反编译）：
  - `HomeActivity` 是唯一组件（无 service/receiver/dream）
  - 左侧大时钟/天气、下方 app 磁贴（`layout.xml` 顺序从 `order` 读）
  - 设置是应用内 web 页面（本地 HTTP 服务器 + `assets/web/index.html`）
- 配置 `/data/data/com.letv.lekids/shared_prefs/settings.xml`：
  - `show_weather=true`（默认有）
  - `large_clock=true`（大时钟：`AbstractC0034i1.f548i`；默认 false=小字时钟）
  - `screensaver_minutes=2`（默认 5；可选 2/5/10/20/0=从不；0 可避免见 05 的崩溃）
  - owner 10028:10028 mode 660

## 4. appdaemon 配置 Launcher.xml

路径 `/data/data/com.stv.appdaemon/shared_prefs/Launcher.xml`（owner 1000:1000 mode 660，`chattr +i`）：

```xml
<map>
<string name="appList">["com.stv.signalsourcemanager","app.orchard.tv.lite","com.stv.deskplatform","com.letv.lekids"]</string>
<string name="apps">["com.letv.lekids","app.orchard.tv.lite","com.stv.deskplatform"]</string>
<string name="launcher">com.letv.lekids</string>
<string name="bootlauncher">com.letv.lekids</string>
<string name="homePagePackageName_com.stv.deskplatform">app.orchard.tv.lite</string>
<string name="homePageApp_com.stv.deskplatform">app.orchard.tv.lite</string>
</map>
```

- `launcher` 与 `bootlauncher` 必须一致，否则开机 `DaemonHandler.handleIntent` 会用 bootlauncher 覆盖。
- `chattr +i` 让 appdaemon 无法改写（如重启不变）；改文件前需 `chattr -i`。
- 开机流程：AMS 解析 HOME → `com.stv.appdaemon/.ui.DaemonActivity` → `DaemonHandler.handleIntent`（bootStart；otaUpdate=false；CheckProcedure 因 upgradingVersionCode=0 直接 false；rebootCheck=false）→ `jumpLauncherNeedCheck` → `getLauncherIntentByPackageName("com.letv.lekids")` → 启动 `HomeActivity`，`finishDaemonActivityStateMachine()`。
- HOME 键：AMS 再次拉起 DaemonActivity → 同样转发到 `com.letv.lekids`。

## 5. 修改记录与回滚

见 `legacy/RESCUE.md` §9 与 `legacy/备份说明.md` §五。核心回滚：
- 恢复亲子应用：`mv /system/app/LeKids.apk.bak /system/app/LeKids.apk`（rw remount）+ `pm install /data/local/backup/lekids_update_5.7.8.1.apk`
- 恢复桌面配置：`chattr -i Launcher.xml` 后改回 `launcher=com.stv.deskplatform`；重装原版 `aerial-lite.apk`

## 6. 2026-12-25：跳过 DaemonActivity（4 个 HOME 入口已禁用）

> ⚠ **2026-12-27 更正**：本节的 `pm disable com.stv.appdaemon/.ui.DaemonActivity` 已于 12-27 恢复启用（该固件物理主页键走 `DesktopManagerService.startDockOrHome → createLauncherIntent()`，包名写死 `com.stv.appdaemon`，必须 DaemonActivity 接住；并设 `device_guided=1` 防开机选择器）。其余 3 个 HOME 组件保持禁用。详见 [11-signalhelper-and-homekey.md](11-signalhelper-and-homekey.md)。下文为 12-25 历史记录。

禁用 4 个 HOME 候选（组件级、可逆）：
```
pm disable com.stv.appdaemon/.ui.DaemonActivity
pm disable com.stv.deskplatform/.ui.activity.ExternalJumpActivity
pm disable com.stv.litemode/com.stv.litehome.activity.HomeActivity
pm disable com.stv.guider/.activities.GuideActivity
```
- `com.stv.guider/.activities.GuideActivity`（StvGuider.apk，系统引导页）是测试 `am start HOME` 时发现的隐藏第 4 个 HOME 候选，必须一并禁，否则 HOME 会落到引导页。
- 验证：`am start -a android.intent.action.MAIN -c android.intent.category.HOME` 直接落到 `com.letv.lekids/app.orchard.tv.lite.HomeActivity`；重启日志无 DaemonActivity，直接 `Displayed com.letv.lekids/...HomeActivity: +2s780ms`。
- 回滚：`pm enable` 上述 4 个组件。
