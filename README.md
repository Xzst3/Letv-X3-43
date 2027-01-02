# Legacy Device Research（老设备研究）

> 原仓库名 `Letv-X3-43`，现整理为多设备研究档案：3 台乐视电视（X3-43 / S50 Air / X3-50）+ 1 台 rkpx3 车机（Android 4.4.4）。
> 仅记录自有设备的实验过程与结果，供后续研究参考。所有修改均有前置备份或回滚方法；仓库不包含分区镜像、签名密钥与厂商专有 APK 的再分发。

## 设备与访问端口总览

| 设备 | 型号 / 系统 | 设备 IP | 最终访问端口 | 探索期临时入口（非最终依赖） |
|---|---|---|---|---|
| Letv X3-43 | Android 4.3 / `mstarnapoli` / `V2202RCN02C080080B07241S` | `192.168.0.106` | `2345` root telnet；`5555` adb（uid 2000 + `/tvservice/su`） | `23456` `com.waxrain.telnetd`（**已卸载**，仅初始提权用） |
| Letv S50 Air | 同 X3-43 固件 | `192.168.0.104`（PC `192.168.0.105`） | `2345` root telnet；`5555` adb（uid 2000 + `/tvservice/su`） | `23456` `com.waxrain.telnetd`（**已卸载**） |
| Letv X3-50 | Android 5.0.1 / `X3_50` / `V2301RCN02C080080B06141S` | `192.168.1.96`（PC `192.168.1.115`） | `2345` root telnet；`5555` adb（uid 2000） | `23456` `com.stv.shellserver`（需前台、重启不自启） |
| rkpx3 车机 | Android 4.4.4 / `rkpx3` / eng `KTU84Q` | `192.168.43.107`（PC `192.168.43.52`） | `23456` ShellServer（**重启后需手动打开应用**）；`5555` adb（临时开启，adbd root） | root 另可用 `car.run_root` 属性触发 init `run_root` 服务；开机由 `/data/local.prop` 自动执行 `/data/local/g` |

各端口启动/连接命令与注意事项见 [docs/01-device-access.md](docs/01-device-access.md)。

## 各设备研究概览

### 1. Letv X3-43（原主题，详见 docs/02~11）

- **探索过程**：
  - 2019 版 `8.0.080S` 无 ADB 入口；通过 U 盘装上 `com.waxrain.telnetd`（23456，uid `u0_a23`）拿到普通 shell，再用 **CVE-2013-6282** exploit 拿到 root（`CapBnd/CapEff=ffffffffffffffff`）。该 telnetd 应用只用于初始探索/提权，**持久化完成后已卸载，不属于最终成品改动**。
  - 找到原厂 `kdmStart.sh` 开机 root 执行链（`/data/media/kdmConfig/upgrade/update.sh`）与 `persist.letv.debuggable=1 → start adbd` 触发器；用自写 ext4/lzop 读取工具分析系统镜像/应用；分析 appdaemon 白名单、Aerial 桌面、广告链路、屏保/休眠、开机时间线与 Home 键链路。
- **最终成品改动**：
  - root/adb：kdm 钩子启动 2345 root telnet + 自我续期；`persist.letv.debuggable=1` + `persist.adb.tcp.port=5555` 开机 adbd；`/tvservice/su`；`/tvservice/kdm_hook.sh` + update.sh `setprop service.launcher.boot.ready 1`（BOOT_COMPLETED ~90s→~31s）。
  - 去广告：`/tvconfig/video.ts` 截断 0；`/fastplay` 广告配置清理 + `chattr +i`；BootAdManager 缓存清理；`com.stv.screenflyter` 4 组件禁用 + 整包禁用；`screen_off_timeout=-2`。
  - 桌面：Aerial Lite 改包名 `com.letv.lekids` + `Launcher.xml` 锁定；`device_guided=1` 保留 `com.stv.appdaemon/.ui.DaemonActivity`（物理主页键依赖）；禁用了另外 3 个 HOME 组件（ExternalJumpActivity/HomeActivity/GuideActivity）；`com.stv.signalhelper` 修 SSM 信号源 NPE；关闭 Aerial 屏保竞态（保留屏保）；精简 7 包使 data 扫描 7.0→5.6s。
- 详细文档：[docs/02](docs/02-root-adb.md)（root/持久化）、[03](docs/03-ads-and-ad-screensaver.md)（广告/屏保）、[04](docs/04-launcher-aerial.md)（桌面）、[05](docs/05-boot-analysis.md)（开机/优化）、[06](docs/06-screensaver-power-dream.md)、[08](docs/08-tools-and-methods.md)、[10](docs/10-final-state.md)（最终状态/回滚）、[11](docs/11-signalhelper-and-homekey.md)（SignalHelper/主页键修正）。

### 2. Letv S50 Air（同固件复用，详见 docs/12）

- **探索过程**：
  - 与 X3-43 同固件；同样先用 `com.waxrain.telnetd`（23456，uid 10022）拿 shell + U 盘 exploit（CVE-2013-6282）提权（约 44s，同一会话完成持久化），**telnetd 已在持久化后卸载**。
  - 复用 kdm 钩子、persist 属性、`/tvservice/su`；新写自制信号源桌面 SignalHome（包名腾挪 `com.letv.lekids`，把原 `/system/app/LeKids.apk` 改名 `.bak` 并卸更新版）；踩到 `device_guided=1 + 禁 DaemonActivity = 卡开机 logo` 的坑并修正。
- **最终成品改动**：
  - root/adb/telnet 2345/5555 同 X3-43；去广告同 X3-43（fastplay/BootAdManager/`video.ts=0`）；
  - 桌面：SignalHome v3.2（`com.letv.lekids`，vc1008，md5 `ca02193f9d0d0550b5533807d6341ad5`）：开机 HDMI 3；HOME 三项菜单（设置开机信号源/本机应用/回到信号源）；信号源画面 BACK 弹 SSM 原生源列表；本机应用页 4 列网格、可打开/应用信息/卸载、浅色弹窗；`DaemonActivity` 保持启用、`device_guided=1`；`Launcher.xml` 锁死；禁用了 deskplatform ExternalJumpActivity、litemode HomeActivity、guider GuideActivity。
- 详细文档：[docs/12-s50air.md](docs/12-s50air.md)。

### 3. Letv X3-50（Android 5.0.1，详见 docs/13）

- **探索过程**：
  - 无 ADB；旧的 `com.waxrain.telnetd` 在 Android 5 显示“服务失败”。改为安装纯 Java ShellServer `com.stv.shellserver`（23456，uid 10014）拿 shell；发现 uid 10014 的 `setprop` 可用（SELinux 关闭）。
  - 内核 3.10.23 对 **CVE-2016-5195 Dirty COW** 未修复：NDK 编译 ARMv7 PIE `dirtycow`（15,448 B，md5 `bf7392199c15ed18fe388d8ed1be01df`），按 `cpu_dvfs_scaling.sh` 页缓存覆盖 + `setprop ctl.start cpudvfsscaling` 以 root 执行；验证完恢复原脚本页缓存。
  - 踩坑：`/system`、`/tvservice`、`/tvconfig` 块设备 `ro=1`；尝试 `blockdev --setrw`+remount 造成死机一次（断电恢复，磁盘未变），之后严禁碰只读分区。
  - root 只读复制 init 脚本确认 `kdmStart.sh`、`persist.letv.debuggable` 触发器、init 服务；改为 U 盘全分区备份；分析 StvAppDaemon 白名单/Launcher.xml、SSM、`framework-letv.jar` DesktopManager、BootAdManager/TVOS 广告链路。
- **最终成品改动**：
  - **持久化 A/B/C**：A = kdm 钩子 `/data/local/qoder_hook.sh`（469 B，md5 `919c6e398109dbb25443fca98eb551e0`）+ `update.sh`：root telnet **2345**（全能力）+ `mount -o bind /data/local/empty_video /tvconfig/video.ts` 屏蔽开机视频 + 5s 自续期；B = `/data/property/persist.letv.debuggable=1` → adb **5555**（uid 2000）；C = `/data/local/tmp/{dirtycow,cpu_dvfs_orig.sh,qoder_hook.sh,installer.sh,reroot.sh}` 恢复套件。
  - **U 盘完整备份**：`/mnt/usb/sda1/X3-50_backup_20270102/` 18 个原始分区镜像（约 6.85GB）+ README + SHA256SUMS（只保留这一份最新完整备份）。
  - **去开机广告**：清 `/data/fastplay/{adconf.xml,dateconf.xml,ordinary/ad_*}` + `chattr +i`；清空并锁定 BootAdManager `files/letv/boot`；`/tvconfig/video.ts` 用 A 钩子 bind 屏蔽（只读分区）。
  - **桌面替换**：自制 SignalHome `com.stv.testapp` v3.2（19,611 B，md5 `98b88640b92cd96443fd8fa2c24c3a5f`，沿用 v3.2 功能）；因 `/system` 只读保护无法改名 `LeKids.apk`，改用 appdaemon 白名单空槽位 `com.stv.testapp`；备份原桌面 `.bak`（`deskplatform_system.apk.bak` md5 `764f8cf4…`、`deskplatform_update.apk.bak` md5 `83fe6f48…`、`Launcher.xml.x350.orig`）；写新 `Launcher.xml`（launcher/bootlauncher=com.stv.testapp，chattr +i）；禁用 4 个 HOME 组件（deskplatform ExternalJump、litemode HomeActivity、guider GuideActivity、lekids ExternalBurrow），**保留 DaemonActivity + NotificationActivity**；重启验证 `AMS → DaemonActivity → com.stv.testapp/.HomeActivity → signalsourcemanager`，无广告、无崩溃。
- 详细文档：[docs/13-x3-50.md](docs/13-x3-50.md)（含设备信息、Dirty COW 原理、A/B/C 脚本、分区备份清单、去广告、桌面、回滚、时间线）。

### 4. rkpx3 车机（Android 4.4.4，详见 docs/14 + docs/15）

- **探索过程**：
  - 通过 ShellServer `192.168.43.107:23456`（普通应用 uid 10063）只读看系统/属性/进程/设备节点；拉取系统 APK 与 `framework.jar`/`services.jar`，梳理车机接口体系：binder `car`/`ICarService`、`registerCallback`/`request`、DataManager 键、ContentProvider、系统广播、CAN/TPMS 原始通道、MCU 串口协议、GOC 蓝牙 socket、GPS HAL、Video/摄像头 VehicleHelper、方向盘/触摸按键、AppDefine 来源 ID 与系统应用 action。
  - 发现普通应用直接 `/system/xbin/su` 被拒（nosuid + 无 Superuser 管理应用）；但 CarService 的 `SET_SYSTEM_PROP` 广播（无权限检查）可以 system 身份设属性：设 `service.adb.tcp.port=5555` + `ctl.restart=adbd` → adb 5555 登录即 `uid=0(root)`；另 `car.run_root` 属性可触发 init 的 root `run_root` 服务执行短命令。
  - 开机动画：`persist.car.bootanimation` 指向 `/data/system/bootanimation.zip`（= `/system/ziqi/bootanim/tuobu_android.zip`，星空→车轮廓→“智能车载”）；`bootanimation` 二进制优先看 `debug.sf.nobootanimation`；工厂页（密码 0000）只能切 DEFAULT 回退内置 Android logo，不能完全关；写入 `/data/local.prop` 的 `debug.sf.nobootanimation=1` 完全跳过。
  - 开机跳转：日志实证 MCU 开机约 20s 会恢复“最后音源”：最后 BT → `onMcuAppChange:BT` 启动 `BtMain`；最后 GPS → 启动 `set..system.gps_app#` 指定的高德 `com.autonavi.amapauto/...UsbFillActivity`；最后 EmptySource(65539) → 不启动任何页，桌面保持。
  - 用户自制 NiSA 桌面 `io.github.ybshayu.ns`（2.0.0 经 adb 安装、用户 U 盘升级 2.0.1）；`pm disable com.android.launcher3` 使 NiSA 成为唯一 HOME。NiSA 自带 `factoryBoot()` 在 rkpx3 上禁用了自身 BootReceiver，不能依赖它。
  - 异常记录：调试期间开启 MCU 原始帧/活动日志并 `save_log` 持续写 `/data/log/log.txt` 时，曾在命令执行中黑屏突然重启一次；日志在 uptime ~570s 处直接中断，无 Android 关机/崩溃记录；关闭全部调试开关后稳定，根因未最终确认（疑似调试负载/车机供电或 MCU 复位）。导航键一度不跳转随后恢复，日志显示 `onMcuKey:47` 链路正常。
- **最终成品改动**：
  - 开机动画：`/data/local.prop` 写入 `debug.sf.nobootanimation=1`（日志 `BootAnimation: boot animation disabled`）；黑屏至桌面首帧约 23s 属正常。
  - 开机防跳转：`/data/local.prop` 增加 `car.run_root=/system/bin/sh /data/local/g`；`/data/local/g`（1105 B，root 0755）开机约 3.5s 启动，只在开机阶段（boot_completed 且已见 NiSA 且 uptime≥50s 前，最长 75s）检查 top，若发现蓝牙/收音机/视频/媒体/GPS/高德被自动拉起，则 `am start HOME` 切回 NiSA 并 `am broadcast ENTER_EMPTY_SOURCE` 切本机音源；日志 `/data/local/g.log`；重启验证 `start 3.46 → done up=50`，无 `guard` 行（本次 MCU 上报空音源，无跳转）。之后脚本退出、不干预正常操作。
  - 桌面：用户自制 NiSA 2.0.1 唯一 HOME；原 `com.android.launcher3` 已禁用（`pm disable`）。
  - root 状态：无持久 telnet；ShellServer 23456 重启后需手动打开；adb 5555 临时开启（重启失效）；开机自动 root 钩子 `/data/local/g` 每次执行；未改 `/system`。
  - 调试项 `persist.car.mcu_debug` / `mcu_cmd_debug` / `mcu_raw_cmd_debug` / `activity_debug` / `persist.car.save_log` 均已设 false；`save_log` 停止触发词在 init.car.rc 里拼成 `=fase`，关闭后需重启才停。
  - 可读车辆数据结论：公开可读 = 方向盘角度（`canbus.steering_value/max_steering_value/has_steering_value`）、室外温度（`android.car.action.OUT_TEMP`）、GPS 速度（`Location.getSpeed()`）、`state.acc/power/brake/vol/mute`、`media.*`/`bt.*`/`radio.*`；车速/转速/档位/车门/空调/雷达无公开键，原始 CAN 通道为 `cbk_set=64`（`request(64,1,{arg_byte_array})` 发）/TPMS `1024`/MCU UART `ttyS0` fun96；刹车 `state.brake` 由 MCU `fun=6` 直接上报。
- 详细文档：[docs/14-rkpx3-car.md](docs/14-rkpx3-car.md)（探索/改动/回滚/时间线）、[docs/15-rkpx3-interfaces.md](docs/15-rkpx3-interfaces.md)（接口使用说明，只写接口用法）。

## 仓库结构

```
README.md
docs/
  01-device-access.md            四设备 IP/端口/连接方式总览
  02-root-adb.md                 X3-43：无 ADB 入口 → CVE-2013-6282 → 持久 root/adb
  03-ads-and-ad-screensaver.md   X3-43：开机广告、fastplay、screenflyter 广告屏保
  04-launcher-aerial.md          X3-43：appdaemon 白名单、Aerial clone、Launcher.xml
  05-boot-analysis.md            X3-43：开机时间线、Aerial 屏保竞态崩溃、优化候选
  06-screensaver-power-dream.md  X3-43：屏幕超时/休眠、Aerial 屏保、Dream 方案
  08-tools-and-methods.md        X3-43：ext4/lzop、telnet 2345、秒杀进程绕过、日志
  09-timeline-references.md      X3-43：时间线与参考链接/致谢
  10-final-state.md              X3-43：最终状态、实测对比与回滚命令
  11-signalhelper-and-homekey.md X3-43：SignalHelper 修 SSM 崩溃；恢复 DaemonActivity 修主页键
  12-s50air.md                   S50 Air（同固件）完整改造记录
  13-x3-50.md                    X3-50（Android 5.0.1）完整改造记录：Dirty COW、A/B/C、U盘18分区备份、去广告、桌面
  14-rkpx3-car.md                rkpx3 车机研究/改造记录：接口调研、禁用开机动画、开机防跳转、root 通道
  15-rkpx3-interfaces.md         rkpx3 车机接口使用说明（CarService/数据键/广播/CAN/MCU/GPS/媒体/蓝牙等）
exploits/                        X3-43 实际使用的 exploit.c / su.c / kdm_hook.sh
scripts/                         实验用 Python/Shell 辅助脚本（注意改 HOST/IP；详见 scripts/README.md）
legacy/                          X3-43 原始文档（RESCUE.md、备份说明.md）
```

## 跨设备关键结论

1. **电视共同点**：3 台乐视电视的持久通道都是 `kdm 钩子 → 2345 root telnet` + `persist.letv.debuggable → 5555 adb`；初始提权都是先用临时 shell 应用（X3-43/S50 Air 用 `com.waxrain.telnetd` 23456，X3-50 用 `com.stv.shellserver` 23456）再跑内核 exploit（CVE-2013-6282 或 Dirty COW）。临时应用在持久化后不再需要（前两台已卸载），属于探索过程而非最终成品改动。
2. **电视遥控/桌面**：X3-43/S50 Air 同固件共用 appdaemon 白名单机制（`com.stv.deskplatform`/`com.letv.lekids`/`com.stv.litemode`/`com.stv.testapp`）和 `Launcher.xml`；**`device_guided=1` 时 `DaemonActivity` 不能禁**（否则卡开机 logo/物理主页键失效）。X3-50 Android 5.0.1 因 `/system` 只读保护改用白名单空槽 `com.stv.testapp`。
3. **车机**：Android 4.4.4 eng 构建，ShellServer 23456 只提供普通 uid；root 依赖 CarService 广播开 adb 5555（adbd root）或 `car.run_root` → init `run_root` 服务；正常状态只在 `/data` 放文件（`/data/local.prop`、`/data/local/g`），不改 `/system`。
4. **车机启动**：要完全无开机动画就设 `debug.sf.nobootanimation=1`（会露出约 20s 黑屏到桌面，属正常）；要桌面开机不跳蓝牙/高德，核心是让 MCU 保持“本机音源 EmptySource”（65539），开机守护脚本 `/data/local/g` 专门在开机阶段兜底自动切回 HOME + EmptySource。
5. **车机数据**：公开数据键只有方向盘角度、室外温度、GPS 速度和 ACC/刹车/媒体/蓝牙/电台状态等；车速/转速/档位/车门/空调/雷达没有公开键；原始 CAN 回调 `cbk_set=64` 是后续继续研究车速/转速的入口（需抓帧 + 按车型解析公式，当时未实测解出）。
6. **异常重启未定论**：车机在大量 MCU 原始日志 + save_log 持续写盘期间出现过一次黑屏硬复位，无 Android 关机/崩溃记录；调试开关已全关并保持稳定，若复发再抓内核/MCU 日志。

## 历史说明（X3-43 原 README 保留）

- 原仓库 commit 记录：`23c7abd` 初始研究归档；`0094cc5` 移除他人成果相关章节；`9ab7bd2` 开机优化实测与最终状态；`cb3c9f0` 修正 X3-43 主页键/SignalHelper 并新增 S50 Air 完整记录。
- 本仓库不包含分区镜像（709MB 等）、签名密钥、厂商专有 APK 的再分发；Aerial 屏保崩溃为偶发竞态，已保留屏保未打补丁；详细历史见 X3-43 各 doc。
