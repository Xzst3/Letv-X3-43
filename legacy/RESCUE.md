# Letv X3-43 (mstarnapoli) — 改动清单 / 风险 / 回滚 / 救援

最后更新: 2026-12-25（§9 = 12-24 换桌面/去广告屏保/关闭自动熄屏；§10 = 12-25 开机优化与最终状态）

---

## 0. 一句话结论（2026-12-24 深夜更新）

**当前状态：设备可正常开机；桌面是改包名的 Aerial（`com.letv.lekids`）；系统广告屏保 4 个入口组件已禁用；屏幕超时已关闭（`screen_off_timeout=-2`，框架按永不超时处理）。**

与最初版本相比，现在**有**几处对原有内容的修改：`/system/app/LeKids.apk` 已改名为 `.bak`、4 个 `com.stv.screenflyter` 组件被禁用、appdaemon 与 Aerial 的配置被改写（详见 §9）。除 `/system/app/LeKids.apk` 改名外，其余分区（boot / recovery / MBOOT / ENV / 分区表等）仍未动过。

---

## 1. 我们新增/改动了什么(完整清单)

### 1.1 /data(新增,可随时删)

| 路径 | 内容 | 作用 |
|---|---|---|
| /data/property/persist.letv.debuggable | "1" | 命中 init.rc 的 `on property:persist.letv.debuggable=1 → start adbd`;开机自动起 adbd |
| /data/property/persist.adb.tcp.port | "5555" | adbd 监听 TCP 5555 |
| /data/media/kdmConfig/upgrade/update.sh | 钩子脚本(663B) | **唯一的开机执行项**:由 kdmStart(init, root)在 class main 阶段执行 |
| /data/local/backup/*.img | 分区备份(见 §3) | 保险 |
| /data/local/qoder_hook.log | 钩子运行日志 | 诊断 |

### 1.2 /tvservice(新增文件,分区开机为 ro)

| 路径 | 权限 | 作用 |
|---|---|---|
| /tvservice/su | 4755 root:root | setuid-root 的 su(给 adb shell 用;App 谱系因 CapBnd 用不了) |
| /tvservice/kdm_hook.sh | 0755 root:root | 钩子母本 |

### 1.3 未改动

- /system:**没有写入任何文件**(昨天对 /system 的 suid 重挂是内存态,已随重启消失)
- /boot /recovery /misc /MBOOT /MPOOL /factory1 /factory2 /tvconfig 等:**从未写入**
- init.rc / init.*.rc / fstab.napoli:在 ramdisk,**无法修改也从未修改**

---

## 2. 风险评估

| 改动 | 会不会影响开机 |
|---|---|
| 两个 persist 属性 | 不会。最坏情况:adbd 起来 / 不起来,与 boot 无关 |
| /tvservice 上三个文件 | 不会。没人自动执行它们;那个分区只多挂了几个文件 |
| kdmConfig/upgrade/update.sh | **会在开机晚期(class main)以 root 执行**,但脚本只做:起 telnetd 2345、setprop ctl.start adbd、延迟 5s 重建自己。任何一行失败都不影响开机(init 不管这个 oneshot 服务的结果) |
| 分区备份 img | 不会。/data/local/backup 只是文件 |

**唯一非零的风险**:钩子如果"卡住"(例如 telnetd 不后台化而阻塞),kdmStart 的循环会停住 → kdmServer 不启动。后果是某个乐视服务不跑,**不是**开不了机。手动跑过一遍已确认它立即返回(hook-exit=0)、2345 正常监听。

---

## 3. 备份

### 3.1 分区镜像(设备上 + PC 各一份)

设备路径 `/data/local/backup/`,PC 路径 `6937cece/backup/`。

| 文件 | 大小 | 内容 |
|---|---|---|
| MBOOT.img (p1) | 3MB | MStar 引导程序(最底层) |
| MPOOL.img (p2) | 2MB | 引导用内存池参数 |
| factory1.img (p3) | 32MB | 出厂参数(device.ini 等) |
| factory2.img (p4) | 32MB | 同上(备份) |
| misc.img (p5) | 512KB | BCB(恢复模式的命令块) |
| recovery.img (p6) | 8MB | 恢复模式系统 |
| boot.img (p7) | 4MB | 内核 + ramdisk(init.rc 都在里面) |
| RTPM.img (p8) | 256KB | 厂商参数 |
| tvservice.img (p12) | 60MB | 电视服务库 + 我们加的三个文件 |
| tvconfig.img (p13) | 32MB | 配置/证书/HDCP 密钥 |
| tvdatabase.img (p14) | 8MB | 数据库 |
| tvcustomer.img (p15) | 16MB | 客户定制 |
| (未备份) system.img (p9) | 512MB | 未改过;需要的话随时可 dump |
| (未备份) userdata (p16) | 5.6GB | 太大;里面是我们的改动,可单独删 |

各区 md5 见设备上 `/data/local/backup/`(dd 后已算过;PC 端拉完再逐一对)。

### 3.2 我们新增文件的源(本地已有)

- `hook/kdm_hook.sh`(与设备上的 md5 一致:829333b54b0f36b30e4b930f29d0dbdb;用 /system/bin/busybox)
- `dump/su`(设备上 /tvservice/su md5: febad5dc659c00327d83008c56e51985)
- (已删除) App 目录里那个 busybox 是只有 8 个 applet 的裁剪版,**不可用**;完整版是固件的 /system/bin/busybox(348 applet)

---

## 4. 回滚(在设备能启动的前提下,任何一条通道都行)

### 4.1 通过 adb(shell → /tvservice/su)

```
adb connect 192.168.0.106:5555
adb shell /tvservice/su -c 'rm -f /data/media/kdmConfig/upgrade/update.sh'
adb shell /tvservice/su -c 'rm -f /data/property/persist.letv.debuggable /data/property/persist.adb.tcp.port'
adb shell /tvservice/su -c 'busybox mount -o remount,rw /tvservice; rm -f /tvservice/su /tvservice/kdm_hook.sh; busybox mount -o remount,ro /tvservice'
```
(注意:su 没有 CAP_DAC_OVERRIDE,删 /data/media 下的文件需要目录可写;若失败,用 4.2。)

### 4.2 通过 2345 root shell(全能力)

```
adb forward tcp:2345 tcp:2345   # 或直接 telnet 192.168.0.106:2345
rm -f /data/media/kdmConfig/upgrade/update.sh /tvservice/su /tvservice/kdm_hook.sh \
      /data/property/persist.letv.debuggable /data/property/persist.adb.tcp.port
```
(/tvservice 是 ro,需先 `mount -o remount,rw /tvservice`。)

### 4.3 通过 23456 telnet + exploit

同 4.2,先 `/data/data/com.waxrain.telnetd/files/exploit` 提权。

### 4.4 恢复某个分区(万一需要)

```
busybox dd if=/data/local/backup/boot.img of=/dev/block/mmcblk0p7 bs=64k
```
⚠️ 只在我们主动改过该分区后才需要;现在不存在这种场景。**还原分区是真正有风险的操作,做之前先问。**

---

## 5. "万一开不了机"的救援顺序

1. **先等 60–90 秒**:TV 冷启动本来就 30s+,别慌。
2. **试 adb**:`adb connect <ip>:5555`(IP 可能变,先扫段)。
3. **试 telnet 23456**:需要先在电视上打开 com.waxrain.telnetd 应用。
4. **试 2345**:钩子起的 root shell(如果 adbd 没起、但系统起来了,它会在)。
5. **都进不去 → 恢复模式**:
   - 这台设备的 recovery(/init.recovery.napoli.rc 实测)里有一个 **root console**:
     `service console /sbin/busybox sh` / `console` / `user root` —— 即 recovery 在串口(ttyS0 115200)上给 root shell。
     进入方式:典型是上电时按住某个键(乐视电视一般是**音量减 + 电源**或**信号源**键),或在 root 下 `busybox reboot recovery`(会写 /misc 的 BCB)。
     ⚠️ 这两个 **都没实测过**;真正的救援要靠串口线接主板的调试口,属于拆机操作。
   - recovery 能用的话,里面的 shell 可以 `mount /data` 后删掉我们的文件,再重启。
6. **U 盘升级**:固件里有 `usbupgrade` / `usbremoteupgrade` 服务,是厂商自己的刷机通道(未验证具体包格式)。

> 结论:真正"变砖"只可能来自"写了 boot / MBOOT / ENV 或分区表"这类操作 —— **我们全都没做**。
> 上面 §5 的 4/5/6 属于"即使不是我们的原因坏了也能自救"的通用预案。

---

## 6. 设备上还有一份同样的备份

`/data/local/backup/`(约 200MB) —— 即使 PC 丢了,从设备上还能拿到。
`/data/local/backup/` 里的文件权限 0644、目录 0755,普通 adb shell 就能读。


---

## 7. 已开机验证通过(2026-12-24)

| 验证 | 结果 |
|---|---|
| 开机 adb 自启(persist 属性) | ✔ 连续 4 次开机都起来(adb connect :5555 → uid 2000) |
| /tvservice 开机仍无 nosuid | ✔ 4/4 次开机 `/tvservice ext4 ro,relatime` |
| /tvservice/su 从 adb 可用 | ✔ uid=0(DAC root,无 CAP_SYS_ADMIN) |
| kdmStart 钩子开机执行 | ✔ hook.log 每次开机多一行 uptime |
| 钩子启动 2345 全能力 root shell | ✔ uid=0,CapBnd=CapEff=ffffffffffffffff |
| 钩子自我续期(reboot 后 update.sh 还在) | ✔ 连续两轮 reboot 验证 |
| **注意** | 钩子用 `/system/bin/busybox`(完整版),**不要**用 App 目录那个裁剪版(缺 sleep/mkdir/cp/chmod,会导致续期失败) |

未决:开机几十秒后 `/system` 会被某进程 remount 成 `ro,nosuid,nodev`(dmesg 有一条 `send sigkill to ... (v.systemupgrade)` 时间吻合,但未实锤)。这不影响钩子(power-off boot 时 /system 先是不带 nosuid 的,且钩子不用 su)。


---

## 8. 2026-12-24 下午:已卸载 com.waxrain.telnetd 应用

- 用 2345 全能力 root 里执行 `pm uninstall com.waxrain.telnetd` → `Success`(在 adb shell 里 pm 被 SIGKILL rc=137;在 su 里段错误 rc=139 —— 这是 pm(Java) 的环境问题,不是权限问题)
- 后果:23456 telnet 消失、exploit 不在设备上(PC 有:dump/exploit,cve-2013-6282/exploit,md5 729c8bb844b1a072918d54e1b9f134eb)
- **不受影响**:adb 5555、2345 全能力 root、/tvservice/su、/data/property 两个 persist 文件、kdm 钩子
- /data/local/backup/app_files 已删除(不再需要)
- 现在只有两条通道:**adb 5555(shell + /tvservice/su → uid0)** 和 **telnet 2345(全能力 root)**

---

## 9. 2026-12-24 晚：换桌面 / 去广告屏保 / 关闭自动熄屏（最新改动）

### 9.1 换桌面（Aerial 改包名 clone）
- 新装：`com.letv.lekids`（把原版 Aerial Lite `app.orchard.tv.lite` 改包名，用户重新签名）→ `/data/app/`，`pm install` 成功
- 原亲子应用两处已处理：
  - `/data/app/com.letv.lekids-2.apk`（5.7.8.1，46.6MB）`pm uninstall com.letv.lekids` 卸载；备份 `/data/local/backup/lekids_update_5.7.8.1.apk`（md5 02846aec37adbe2c36227e463a446f7d）
  - `/system/app/LeKids.apk`（3.2.5，15,849,073 B）改名为 `/system/app/LeKids.apk.bak`（先 remount rw，完事恢复 ro）
- 旧 Aerial `app.orchard.tv.lite` 已 `pm uninstall`（旧 `/data/app/app.orchard.tv.lite-1.apk` 已删）
- `/data/data/com.stv.appdaemon/shared_prefs/Launcher.xml` 改写：
  - `launcher=com.letv.lekids`、`bootlauncher=com.letv.lekids`；`appList/apps` 保留 deskplatform/aerial 并加入 lekids；owner 1000:1000 mode 660，`chattr +i`
  - 依据：appdaemon 的 `RegisterLoaders` 只认 4 个包名（deskplatform / com.letv.lekids / litemode / com.stv.testapp），其它包会被 `getLauncherPackageName()` 重置回 deskplatform
- `/data/data/com.letv.lekids/shared_prefs/settings.xml`：
  - `show_weather=true`、`large_clock=true`、`screensaver_minutes=2`；owner 10028:10028 mode 660

### 9.2 系统广告屏保禁用（com.stv.screenflyter / StvScreenSaver.apk）
- 组件级 `pm disable` 4 项（可逆）：
  - `com.stv.screenflyter/.app.ScreenSaverReceiver`
  - `com.stv.screenflyter/.app.LockScreenService`
  - `com.stv.screenflyter/.app.LetvDreamService`
  - `com.stv.screenflyter/.app.MainActivity`
- 之后 `am force-stop com.stv.screenflyter`
- 链路（2019 系统实证）：
  - `screen_off_timeout` 到点 → `SCREEN_OFF` → `LockScreenService` 延迟 500ms 启动 `MainActivity` 广告页；另有 `LetvDreamService` 通道
  - GlobalSetting 开机时若 `0 < screen_off_timeout <= 720000` 会发 `com.letv.action.SCREEN_SAVER_ON`，用来拉起 `LockScreenService`
  - `services.jar` 中仅 `WhiteListUtil` 把 screenflyter 列入常驻/白名单，不是启动器

### 9.3 关闭自动熄屏（screen_off_timeout=-2）
- 执行：`settings put system screen_off_timeout -2`（GlobalSetting 里的“关闭”值就是 -2）
- 验证：`settings get` = -2；`dumpsys power` 中 `mScreenOffTimeoutSetting=-2`、`mUserActivitySummary=0x1`
- 框架依据：`PowerManagerService.getScreenOffTimeoutLocked()`：`int timeout = mScreenOffTimeoutSetting; if (timeout < 0) timeout = Integer.MAX_VALUE;`
- 开机不会重置：GlobalSetting `b.h.L()` 只在 `-1` 或 `2147483647` 时改回 240000；广播条件 `>0` 也不命中 -2
- 回退：`settings put system screen_off_timeout 240000`（或 UI 选 4 分钟）

### 9.4 2026-12-24 22:31 黑屏事件复盘
- 22:31:02.383 `OMXCodec: [OMX.MS.AVC.Decoder] Timed out waiting for output buffers: 0/4`（云视听解码器超时）
- 22:31:04.339 `PowerManagerService: Going to sleep due to screen timeout...`（睡）
- 22:31:07.563 `am_pause_activity ... VideoPlayActivity`（睡后暂停）
- 机理：云视听播放/暂停时靠 `SCREEN_BRIGHT_WAKE_LOCK`（WindowManager，WorkSource{10006}）阻止超时；解码器异常后该锁被撤，而最后一次用户操作早已超过 4 分钟 → 超时条件立刻命中，秒睡
- 22:56:16 的 ShutdownThread 是误注入 `KEYCODE_POWER(26)` 造成的关机；22:56:27 的 `ACTION_SHUTDOWN` 才拉起 `com.le.lepay.tv/.ShutdownReceiver`（与云视听无关）
- 休眠态下返回键不唤醒（该机只认电源键）；唤醒日志 `Waking up from sleep...`
- 复盘后已将 `screen_off_timeout` 改为 -2，避免类似情况再次自动熄屏

### 9.5 本次回滚方法
- 恢复广告屏保：`pm enable com.stv.screenflyter/.app.ScreenSaverReceiver` 等 4 个组件
- 恢复屏幕超时：`settings put system screen_off_timeout 240000`
- 恢复原亲子应用：`mv /system/app/LeKids.apk.bak /system/app/LeKids.apk`（remount rw 后）；/data 里的更新版需从 `/data/local/backup/lekids_update_5.7.8.1.apk` 装回（`pm install`）
- 恢复桌面配置：`Launcher.xml` 改回 `launcher=com.stv.deskplatform`（先 `chattr -i`）；重新安装原版 `aerial-lite.apk` 可恢复旧 Aerial

---

## 10. 2026-12-25 开机优化与最终状态

### 10.1 已做的优化（重启后已验证）
- **跳过 DaemonActivity**：禁用 4 个 HOME 入口组件，AMS 开机直接启动 Aerial（`Displayed com.letv.lekids/...HomeActivity: +2s780ms`，日志无 DaemonActivity）：
  - `com.stv.appdaemon/.ui.DaemonActivity`
  - `com.stv.deskplatform/.ui.activity.ExternalJumpActivity`
  - `com.stv.litemode/com.stv.litehome.activity.HomeActivity`
  - `com.stv.guider/.activities.GuideActivity`（隐藏的第 4 个 HOME 候选，`am start HOME` 测试时发现）
- **kdm 钩子增加 `setprop service.launcher.boot.ready 1`**（`/tvservice/kdm_hook.sh` + `/data/media/kdmConfig/upgrade/update.sh`，md5 `4d54b6e13f85818641e0d74eea379b83`；原版备份在 `hook/kdm_hook.sh.orig`）：
  - AMS `sendBootCompleted` 等该属性；原来没人置位、要等 90s 强制分支（`MSG_BOOT_COMPLETE_MAX`）
  - 实测：首次 `sendBootCompleted false` 14:21:08.936 → `launcher boot 1, true` 14:21:40.294 → GlobalReceiver 收到 BOOT_COMPLETED 14:21:40.410（systemReady 后 ~31s，省 ~53s）
- **精简 7 个包**（`pm uninstall` 卸 /data 更新版 + `pm disable` 整包禁用）：
  - `com.stv.reportlog`（StvLogReport）
  - `com.stv.screenflyter`（系统广告屏保；4 组件此前已禁）
  - `com.stv.feedback`（问题反馈）
  - `com.le.lepay.tv`（乐购）
  - `com.letv.leso`（万象搜索）
  - `com.kuyun.common.androidtv`（酷云TV）
  - `com.stv.smartControl`（多屏看看；投屏/多屏互动，确认无用）
- **`/tvconfig/video.ts` 试改名**（→video.ts.bak）验证 tvos AdvertPlayer 阶段不变后，**已改回** `video.ts`（仍 0 字节）

### 10.2 2026-12-25 重启实测（对比上次）
- 无 DaemonActivity；Aerial 直接 `Displayed +2s780ms`
- boot_progress(ms)：zygote 7761；pms_system_scan 10908 → pms_data_scan 12187 → scan_end 17787 → **data 扫描 5.6s（上次 7.0s，省 1.4s）**；ams_ready 19607（上次 20149）；enable_screen 20754（上次 21800）
- BOOT_COMPLETED 于 systemReady 后 ~31s（原 ~90s）
- 7 个包禁用后无异常日志；Aerial 自带屏保竞态崩溃仅偶发，**保留屏保不禁用**（`screensaver_minutes=2`），报告见 `Aerial-screensaver-crash-report.md`

### 10.3 保留未动 / 未做
- 保留：`com.tv.screenmaster`（电视屏幕大师）、`com.lap.devicescanner`（设备优化）、`com.letv.combine`（combine-player，无正常入口、缺参数 NPE）、`com.letv.tvos.intermodal`（联运服务）、`com.stv.bootadmanager`（广告管理）等
- 未做：Dream 屏保 App、Aerial 崩溃 smali 修复、OTA 防护
- 同固件机型（如 S50 Air）可复用同一思路（包名/路径/组件一致）
- 本次修改任务告一段落，设备最终状态以本节为准

---

## 11. 2026-12-27 后续修复：信号源崩溃（SignalHelper）+ 物理主页键恢复（DaemonActivity）

- **信号源崩溃**：Aerial 桌面不设 `DesktopManager` 标签 → 重启后 `getEnabledDesktopTags()` 为 null → SSM `SourceBase.enableSignalDesktop()` for-each 空指针 → 按信号源键点选报 “SignalSourceManager 已停止运行”（栈：`SourceBase.enableSignalDesktop(SourceBase.java:1300) ← MainActivity.onResume(MainActivity.java:338)`）。
  - 修复：装独立应用 `com.stv.signalhelper` v1.1（APK `out/SignalHelper-com.stv.signalhelper-v1.1.apk`，md5 `b43c92678c30dcf9fe63a890b5a3f124`；源码 `s50air_work/signalhelper/`）：开机 `BootReceiver` 与选择页启动时反射 `DesktopManager.setEnabledDesktopTags(new String[]{"none"})` + `setCurrentDesktopScreen("none")`（非 null 且不含 `signal` → 不崩；SSM 的 BACK 直接 finish 回 Aerial 不弹源列表）；`SourcePickerActivity`（“信号源”图标）动态列 `getSupportInput()` 支持的源，选源后带 `extraPort` 拉起 SSM 并退出自己。
  - 实测：设标签日志 `SignalHelper: desktop tags set to [none]`；SSM `extraPort=HDMI 3` 无 FATAL；BACK 回 Aerial；遥控器信号源列表点选正常。
- **物理主页键没反应**：该固件 HOME 键链路为 `PhoneWindowManager.launchHomeFromHotKey → startDockOrHome → DesktopManager.startDockOrHome → DesktopManagerService.startDockOrHome → createLauncherIntent()`，其中 `setPackage(getLauncherPackageName("com.stv.launcher", "com.stv.appdaemon"))` = `com.stv.appdaemon`，唯一 HOME 组件是 `com.stv.appdaemon/.ui.DaemonActivity`。§10 为跳过中转禁用了它；X3-43 `device_guided=0` 时开机通用 HOME 只剩 Aerial 所以正常，但物理主页键解析不到 DaemonActivity → NPE 被 catch（`Error while switching to desktop`）→ 无反应（当时只测了 `am start HOME`，漏测物理主页键）。
  - 恢复：`pm enable com.stv.appdaemon/.ui.DaemonActivity` + `settings put secure device_guided 1`（device_guided=1 让 AMS 开机 HOME 也限定到 appdaemon，避免 2 个 HOME 候选弹选择器）。实测主页键 `DaemonActivity → LauncherManager(com.letv.lekids → app.orchard.tv.lite.HomeActivity) → Aerial` 正常。
  - 结论：§10 的“跳过 DaemonActivity 中转”已回退，开机恢复 `AMS → DaemonActivity → appdaemon → Aerial`（多 ~0.8–1.5s）；其余 3 个 HOME 组件（deskplatform ExternalJumpActivity、litemode HomeActivity、guider GuideActivity）仍禁用。
- **回滚主页键修复（不建议）**：`settings put secure device_guided 0; pm disable com.stv.appdaemon/.ui.DaemonActivity`；卸载 SignalHelper：`pm uninstall com.stv.signalhelper`。
