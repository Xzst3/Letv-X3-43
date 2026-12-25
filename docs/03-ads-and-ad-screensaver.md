# 03 开机视频广告与系统广告屏保

## 1. 15 秒“乐融”开机视频

- 真身：`/tvconfig/video.ts`（设备原版 6,301,384 B，MPEG-TS，2019-07-24）。不是 `/fastplay` 那套（那是 tvos 的 `adconf.xml`/`ordinary/ad_*.ts` 另一层）。
- 依据：2024 极简固件的 `tvconfig` 里该文件 size=0，且 `boot.ini` 的 LOGO_ON/MUSIC_ON 未改 → 作者去广告做法就是截断它。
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
