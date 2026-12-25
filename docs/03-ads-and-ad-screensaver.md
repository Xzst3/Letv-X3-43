# 03 开机视频广告与系统广告屏保

## 1. 15 秒“乐融”开机视频

- 真身：`/tvconfig/video.ts`（设备原版 6,301,384 B，MPEG-TS，2019-07-24）。不是 `/fastplay` 那套（那是 tvos 的 `adconf.xml`/`ordinary/ad_*.ts` 另一层）。
- 依据：把 `/tvconfig/video.ts` 截断为 0 后重启，用户确认 15s 广告消失；原文件已完整备份（见下）。
- 操作：
  ```
  busybox mount -o remount,rw /tvconfig
  : > /tvconfig/video.ts
  busybox mount -o remount,ro /tvconfig
  ```
  （或 `busybox truncate -s 0`/`dd`；重启后用户确认 15s 广告消失）
- 原视频已从 `backup/tvconfig.img` 提取到 `backup/extracted/device_bootvideo_lerong.ts`（md5 `0817a761c1f6f5cf99a8c32751162850`）。
- `/fastplay` 的 tvos 广告：`adconf.xml`、`dateconf.xml`、`ordinary/ad_*.xml/.ts` 已删；`chattr +i /fastplay /fastplay/ordinary`（注意 `chattr +i` 只保护本目录增删，不阻止子目录已有文件被覆写）；BootAdManager 的缓存 `files/letv/boot/*.ts` 清空并锁定。

## 2. 系统广告屏保 `com.stv.screenflyter`（StvScreenSaver.apk）

- 包：`com.stv.screenflyter`，**sharedUserId=android.uid.system**；`/system/app/StvScreenSaver.apk` v1.1.1（vc 30）+ `/data/app/com.stv.screenflyter-1.apk` v1.1.2（vc 31，2021 更新）。
- Manifest 组件：
  - Activity `.app.MainActivity`（广告页；filter: `android.intent.action.MAIN`、`com.stv.screensaver.action.start`、`android.intent.open.shopping.mode.setting`）
  - Receiver `.app.ScreenSaverReceiver`（`com.letv.action.SCREEN_SAVER_ON`）
  - Service `.app.LockScreenService`
  - Service `.app.LetvDreamService`（`android.service.dreams.DreamService`，`BIND_DREAM_SERVICE`）
- 2019 系统框架/应用实证的链路：
  1. `Settings.System.screen_off_timeout`（GlobalSetting“屏保时间”：`关闭=-2` / `4分钟=240000` / `8分钟=480000` / `12分钟=720000`；默认/当前 240000）
  2. 到点 → PowerManagerService `Going to sleep due to screen timeout...` → `SCREEN_OFF` 广播
  3. `LockScreenService`（由开机时的 `SCREEN_SAVER_ON` 经 `ScreenSaverReceiver` 拉起，动态注册 `SCREEN_ON/SCREEN_OFF`）收到 `SCREEN_OFF` → `Handler.postDelayed(500ms)` → `startActivity(MainActivity)`
  4. `MainActivity` 拿 `SCREEN_BRIGHT_WAKE_LOCK`（flags `0x30000006`）亮屏并显示广告（AliSdk / CIBN 广告；`persist.letv.screensaverchange=10` 等属性参与时长）
  5. 另一条通道：`LetvDreamService.onCreate` 立刻 `startActivity(android.intent.open.shopping.mode.setting)`（MainActivity）并 `PowerManager.userActivity`+`finish()` 退出 Dream
  6. 开机时 GlobalSetting 的 `GlobalReceiver`（BOOT_COMPLETED）读取 `screen_off_timeout`，若 `0<值<=720000` 则发 `com.letv.action.SCREEN_SAVER_ON` 用于拉起 `LockScreenService`
  7. `services.jar` 里 `com.android.server.am.WhiteListUtil` 把 screenflyter 加入常驻/存活白名单；`GlobalSetting` 的 `as.java` 在用户改屏保时间时也发 `SCREEN_SAVER_ON`
- 禁用（组件级，可逆）：
  ```
  pm disable com.stv.screenflyter/.app.ScreenSaverReceiver
  pm disable com.stv.screenflyter/.app.LockScreenService
  pm disable com.stv.screenflyter/.app.LetvDreamService
  pm disable com.stv.screenflyter/.app.MainActivity
  am force-stop com.stv.screenflyter
  ```
  状态记录在 `/data/system/users/0/package-restrictions.xml`；`pm enable` 同名组件可恢复。
- 另一层：`settings put system screen_off_timeout -2`（见 `06-screensaver-power-dream.md`），框架把负数当 `Integer.MAX_VALUE`，不会自动熄屏/睡眠。

## 3. 已知遗留

- 关掉 screenflyter 后，4 分钟到点若无人操作会直接 `Asleep`（屏幕黑），不会再弹广告；由于又设置了 `screen_off_timeout=-2`，现在不会自动睡。
- 安全提醒：在 root shell 里**不要注入 `KEYCODE_POWER(26)`**：这台电视在睡眠/待机态下会走 ShutdownThread 关机（2026-12-24 22:56 实测教训）。

## 4. 2026-12-25 精简：卸载更新 + 整包禁用 7 个包

每个先 `pm uninstall`（卸 /data 更新版，Success，回退 /system 内置版）再 `pm disable`（整包禁用）。真实应用名用 aapt 读 APK 核对：

| 包名 | 真实应用名 | 大小 | 说明 |
|---|---|---|---|
| com.stv.reportlog | StvLogReport | 10.7MB | 无图标无启动页，系统日志上报 |
| com.stv.screenflyter | （无 label） | 5.7MB | 系统广告屏保（4 组件此前已禁） |
| com.stv.feedback | 问题反馈 | 3.1MB | FeedbackActivity |
| com.le.lepay.tv | 乐购 | 6.2MB | 乐视商城/购物（非“乐视支付”） |
| com.letv.leso | 万象搜索 | 4.5MB | 搜索（WelcomeActivity） |
| com.kuyun.common.androidtv | 酷云TV | 3.5MB | 系统更新版 |
| com.stv.smartControl | 多屏看看 | 16.1MB | 投屏/多屏互动（Hpplay 乐播 SDK），确认无用后删除 |

**保留/未动**（已核对真实名称）：`com.tv.screenmaster`=电视屏幕大师（屏幕检测/校准，非投屏）、`com.lap.devicescanner`=设备优化、`com.letv.combine`=combine-player（戏曲/广场舞+订单/支付/播放历史类内容 App，无桌面入口，`BurrowProxyActivity` 需要外部跳转参数，直接启动 `MineActivity` 报 NPE `JumpConfig.isDance:76`）、`com.letv.tvos.intermodal`=联运服务、`com.stv.bootadmanager`=广告管理、`com.letv.tvos.appstore`=应用中心、`com.stv.systemupgrade`=系统更新、`com.stv.t2.account`=超级电视账号、`com.stv.ucenter`=个人中心、`com.stv.voice`=超级语音、`com.tvos.store.music`=Music。

效果：`/data/app` 减少约 50MB；PMS data 扫描从 ~7.0s 降到 ~5.6s；禁用后重启无异常日志（见 `05-boot-analysis.md` §5）。
