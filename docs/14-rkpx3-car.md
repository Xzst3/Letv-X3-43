# 14 rkpx3 车机研究记录（Android 4.4.4，2027-01-02）

设备：rkpx3 车机（`ro.product.device=rkpx3`，Android 4.4.4 KTU84Q，`eng.dufeng.20160630.164302` test-keys）
内核：`3.0.36+ #133 SMP PREEMPT Tue Jul 5 20:30:37 CST 2016 armv7l`
屏幕：1024x600，density 240；`ro.build.type=eng`，`ro.debuggable=1`，`ro.secure=0`，SELinux disabled
IP：`192.168.43.107`（当时 PC `192.168.43.52`）
端口：`23456` ShellServer（普通应用，需手动打开）；`5555` adb（临时开启，adbd root）
接口说明独立成文：[docs/15-rkpx3-interfaces.md](15-rkpx3-interfaces.md)

> 桌面 NiSA（`io.github.ybshayu.ns`，2.0.1）是用户自制应用，本记录只记录适配/安装/系统侧改动，不包含桌面开发。
> 本机只改了 `/data` 与包管理器禁用状态，**没有修改 `/system`**。

---

## 1. 接入、Shell 与 root 通道

### 1.1 初始接入

- 用户提供的 ShellServer 应用 `com.stv.shellserver` 监听 `23456`（`uid=10063(u0_a63)`，普通权限）。
- 重启后 ShellServer 不会自动启动，需要用户在车机上手动打开一次应用；端口恢复后可用 `scripts/sh_tool.py` 或 `scripts/car_fetch.py` 连接。
- 应用数据目录 `/data/data/com.stv.shellserver/files` 初始不存在，用其 shell 建了 `mkdir -p`，后续 boot template/日志放在这里。
- 系统概况：`ps`、`getprop`、`/system/app`、`/system/ziqi`、`/dev`、`ls /proc` 等均在普通 uid 下只读检查；`/data/log` 当时不可读（后来由调试日志保存生成）。

### 1.2 root 现状与开启方式

- 普通应用 **不能直接用 `su`**：
  - 设备是 eng build（`ro.debuggable=1`、`ro.secure=0`、`ro.adb.secure=0`）；
  - `/system/xbin/su` 是旧版 Koushikdutta Superuser（带 setuid 位，另有 `su --daemon` root 进程由 init 启动），但 `/system` 挂载带 `nosuid`，且 Superuser 管理应用未安装，应用 uid 执行 `/system/xbin/su -c id` 返回 `Permission denied`。
  - `/system`：`ro,noatime,nodiratime,user_xattr,barrier=1,data=ordered,discard`；`/data`：`rw,nosuid,nodev,...`。
- **通道 A：CarService 广播设置系统属性 → 开 adb 5555（root）**
  - CarService 的 `CarReceiver` 接收 `android.car.action.SET_SYSTEM_PROP`（无权限检查），在 `CarMainHandler` 里直接 `SystemProperties.set(key, value)`（system 身份）。
  - 用 ShellServer 发：
    ```sh
    am broadcast --user 0 -a android.car.action.SET_SYSTEM_PROP --es key service.adb.tcp.port --es value 5555
    am broadcast --user 0 -a android.car.action.SET_SYSTEM_PROP --es key ctl.restart --es value adbd
    ```
    注意 Android 4.4 的 `am broadcast` 必须加 `--user 0`，否则报 `INTERACT_ACROSS_USERS`。
  - `adbd` 本身是 root（`/sbin/adbd`，uid 0），连接 `adb connect 192.168.43.107:5555` 后 `adb shell id` = `uid=0(root)`。
  - `service.adb.tcp.port` 不是持久属性；重启后 5555 关闭，需要时重发上面两条广播。
- **通道 B：`car.run_root` 属性 → init `run_root` 服务（root）**
  - `init.car.rc`：`service run_root /system/bin/run_root`（user root、disabled、oneshot），`on property:car.run_root=* → restart run_root`。
  - `/system/bin/run_root` 内容：取 `car.run_root` 属性值，执行该命令，stdout 重定向到 `/dev/ttyConsole`。
  - 通过 ShellServer 发 `SET_SYSTEM_PROP`（key=`car.run_root`，value=命令）即可让 root 执行单条命令；属性值要短（触摸测试命令 61 字符成功；80 字符的 cp 命令广播未生效）。
  - **开机自动 root 钩子**：本机 `ro.debuggable=1`，init 会加载 `/data/local.prop`；其中 `car.run_root=/system/bin/sh /data/local/g` 每次开机触发 `run_root` 服务，以 root 运行 `/data/local/g`（防跳转脚本）。
- 备用资料：`/system` 下也没有 `init.d`/`install-recovery.sh`；boot 镜像 rootfs 资料在本地 `car_work/boot/rootfs/`（含 init.rc、init.car.rc、init 二进制），init 二进制在 `ro.debuggable=1` 时读取 `/data/local.prop`。

### 1.3 ShellServer / adb 实测坑

- ShellServer 连接偶发超时/拒绝；设备全部服务未起来时需等待或确认已打开应用。
- `adb push/install` 非常慢（3.6MB 的 APK 用了 112 秒）且中途易 `offline`；批量文件优先 ShellServer 通道；小文件文件写入可通过 adb root + base64 写 `/data/local`。
- `adb` 路径：`D:/Programs/LDPlayer9/adb.exe`；Git Bash 传远端路径需 `MSYS_NO_PATHCONV=1`。
- Android 4.4 `am broadcast` 必须 `--user 0`。

---

## 2. 接口体系调研（结果见 docs/15）

详细接口表已整理为 [docs/15-rkpx3-interfaces.md](15-rkpx3-interfaces.md)，这里只记录探索范围与结论：

- **主服务**：binder 服务名 `car`，接口 `android.car.server.ICarService`（类在 `/system/framework/framework.jar`）；车机服务代码通过 `/system/etc/carservice.conf`（本机不存在，走默认包 `android.car.server`）由 `CarServiceBase` DexClassLoader 加载到 system_server。
- `registerCallback(Bundle info, ICarCallback cb)`：`info` 键 `cbk_set`（PRO_TYPE 位掩码）、`key_filter`（前缀或 `"*"`）、`name`；`ICarCallback.onCarCallback(type, what, data)` / `onCarGetClientData`。
- `request(type, what, Bundle)`：type 1 Main（进/退应用、发 MCU 键、取当前来源、音量、DataManager 100..107 读写等）、2 Radio、4 BT、8 Video、16 Setting（请求表无独立 handler，设置走 type1 的 `set.*` 键）、64 CanBusCmd、128 Update、256 CanbusUpdate、512 Dsp（本版本为空实现）、1024 TpmsCmd。
- `getService("bt", null)` 返回蓝牙 Messenger Binder；`ContentResolver` 导出 provider：`content://carsetting/`（`GET`/`GETALL`/`SET_<key>`/`SETALL`/`DEL_`/`DELALL`/`DUMP`）、`content://carbt/`（phonebook/calllog）、`content://com.android.ecar.provider.contacts/phonebook`。
- CarReceiver 接收的动作（`CAR_KEY`、`MCU_KEY`、`POWER_KEY`、`BEEP`、`BT_PICKUP/HANGUP`、`SHOW_AUDIO_PANEL`、`TOGGLE_MUTE`、`SET_MUTE`、`SET_SYSTEM_PROP`、`ENTER_EMPTY_SOURCE`、`TAKE_SCREENSHOT` 等）；CarService 发出的 sticky/普通广播（`ACC_STATE`、`OUT_TEMP`、`EQ_SETTING_CHANGED`、`LOUD_SETTING_CHANGED`、`BT_HFP_STATE_CHANGED`、`BT_A2DP_STATE_CHANGED`、`CAR_SERVICE_STARTED`、`SYSTEM_FIRST_BOOTED` 等）。
- 按键：触摸面板配置文件 `/system/ziqi/touch_key/zcc_3361`；CarKey 1..25、McuKeyDefine 码值；音量/媒体键由 CarInputController 拦截；`android.car.action.CAR_KEY` / `request(1,3)` / `request(1,8)` 可主动发按键。
- 媒体/电台/蓝牙/音效/GPS：media 数据键 `media.is_playing` / `media.id3`（Bundle: file,title,artist,album,curr,total）/ `media.index`；RadioData 字段顺序与广播 `RADIO_CMD`；BT 回调状态/电话本/`bt.*` 键/GOC 底层 socket（`goc_control`/`goc_data`/`goc_serial`/`goc_spp`，命令 `AT#..`）；`set.audio.*` 音效键；GPS 走标准 `LocationManager`（`gps` provider）；HAL `/system/lib/hw/gps.default.so`、`/system/etc/zsgps.conf`（`/dev/ttyS3` 921600）。
- 视频/摄像头：`VehicleHelper`（`libvehicle_jni.so`，`/dev/vehicle` ioctl、`/dev/vehicle_t132` ezioctl）控制 CVBS/DVD、信号检测、亮度/对比度/饱和度、镜像、窗口矩形旋转；`CarJni`（`/dev/encrypt`）读写板卡 ID。
- 车辆数据：**公开全局数据键确认可读的是方向盘角度（`canbus.steering_value` / `canbus.max_steering_value` / `canbus.has_steering_value`）、室外温度（sticky `android.car.action.OUT_TEMP` extras `out_temp`/`text_color`/`text_size`）、GPS 速度（`Location.getSpeed()` m/s）以及 `state.acc/power/brake/vol/mute`、`media.*`、`bt.*`、`radio.*` 等**。车速/转速/档位/车门/空调/雷达没有公开数据键（`canbus.state.*` 只是 `CanbusManager` 过滤前缀里保留的键名，这个 GM 版 carCanbus 未写入）。
- 原车 CAN 通道：`request(64,1,{arg_byte_array})` 发帧；`cbk_set=64` 回调 `onCarCallback(64,0,data)` 取 `arg_byte_array`；TPMS 通道 `request(1024,1,...)` / `cbk_set=1024`；MCU 串口 `/dev/ttyS0` 38400 帧 `AA len counter fun sub data checksum 55`，fun `96`(0x60) sub 0 为 CAN 数据。当时只确认接口与 carCanbus 内部解析位置，**未实测抓帧、未解出车速/转速的 CAN ID/公式**；`state.brake` 由 MCU `fun=6` 状态帧直接上报（`McuCallbackImpl.onBreakState` → `DataManager.setInt("state.brake", n)`），不经过 CAN 解码。
- 转向/按键配置：`/system/ziqi/touch_key.conf` 列面板；`/system/ziqi/app_setting_list.conf`、`def_app_disable.conf`；`/system/ziqi/canbus_name_cn.conf`；系统版本 `SYSTEM:RK1_V01_C00_B01_2016-06-30 / APP:RK1_V03_C13_B0003_2016-07-19`；canbus 版本属性 `car.canbus_version=SGM_00_000_H1.00_211_V1.29.1608061`、MCU `car.mcu_version=AUG 15 2016 685X TPab`。
- 系统应用包集合：carService(gm_2016-07-12_1455)、carProvider、carCanbus(gm_2016-07-19)、carSpecialSetting、carFactorySetting、carLauncher3(tb_bk_old_2016-07-19)、carMediaEx、carRadio、carBT、carGpsLoader、carGOC(GocSdk)、carVideo_Camera、carAudioSetting、carBoardCheck、carUpdate、carFloatBall 等；本地 `car_work/jadx` 保存了分析资料。

---

## 3. 开机动画研究与完全禁用

### 3.1 原状态与文件

- `persist.car.bootanimation=/data/system/bootanimation.zip`；该文件 17,032,185 B，与 `/system/ziqi/bootanim/tuobu_android.zip` md5 相同：`e45d0285f3230871786f5f5464b27eda`。
- 动画内容（`desc.txt`：`1024 600 20`、`p 1 0 1`、`p 0 30 2`）：1024x600、20fps；`1/` 207 张 jpg 播放一次（约 10.35s，地球/星空→车轮廓→“智能车载”），`2/` 59 张 jpg + 30 帧停顿无限循环（约 4.45s/轮）。
- `/system/ziqi/bootanim/` 只有这一个 zip；`/system/ziqi/logo/` 25 张 PNG + `android.png`；静态开机 logo 另存于 `logo` 分区（`/dev/block/platform/emmc/by-name/logo` → `mmcblk0p4`，4MB），与 zip 动画是两套机制，未改动。
- 工厂设置 app（`android.car.action.FACTORY_SETTING`，密码 0000）的“开机动画”页 `BootAnimFragment`：列出 DEFAULT + `/system/ziqi/bootanim/*.zip`；长按条目生效：选 zip 复制到 `/data/system/bootanimation.zip` 并设 `persist.car.bootanimation=/data/system/bootanimation.zip`；选 DEFAULT 会清空属性并删除 `/data/system/bootanimation.zip`。`FactoryReceiver` 还支持 `android.car.action.SET_BOOTANIM`（从 `/system/ziqi/bootanim_hidden/`，本机无此目录）和 `SET_LOGO`（写 logo 分区）。
- 结论：工厂页**没有“完全关闭”项**；选 DEFAULT 后 `bootanimation` 找不到 `/data/local/bootanimation.zip` 和 `/system/media/bootanimation.zip`，走内置 Android logo（`images/android-logo-mask.png`/`android-logo-shine.png`），不是无动画。

### 3.2 `/system/bin/bootanimation` 行为（本机二进制）

1. `main()` 首先读 `debug.sf.nobootanimation`（默认 `"0"`），非 0 → 打日志 `boot animation disabled` 并直接 `return 0`，不创建 Surface。
2. 否则 `readyToRun()` 依次尝试 `/system/media/bootanimation-encrypted.zip`（加密时）、`/data/local/bootanimation.zip`、`/system/media/bootanimation.zip`；再根据 `persist.car.bootanimation` 打开指定 zip；成功则用该 zip 播放；失败/未设置则回退上述默认路径，都打不开则内置 Android logo。
3. 关机动画独立：`-shutdown` 参数 + `persist.car.shutdownanimation`、`/data/local/shutdownanimation.zip`、`/system/media/shutdownanimation.zip`（本机都没有）。本机也无 `/system/media/audio/boot.ogg`，无开机声音；`first_sound` 服务启动脚本 `/system/bin/first_sound` 但 `init.svc.first_sound=stopped`。

### 3.3 完全禁用（最终采用）与黑屏解释

- 本机 `ro.debuggable=1`，init 会加载 `/data/local.prop`；写入 `debug.sf.nobootanimation=1` 即可在每次开机让 bootanimation 直接退出。
- 日志验证：`I/BootAnimation(310): boot animation disabled`。
- **黑屏是正常现象**：bootanimation 退出后不创建动画 Surface，SurfaceFlinger/WindowManager 要等桌面第一帧画好才开屏；原动画本来把这段时间盖住了，现在露出黑屏。
- 启动时间线（日志实测）：CarService/AllAppInfo dump ~17.5s → DataManager 读 provider ~19.0s → `io.github.ybshayu.ns/.HomeActivity` 启动 ~19.2s → `Displayed +3.7s`（约 23s 见桌面）→ `BOOT_COMPLETED` 约 44s。原 launcher3 时期约 15~20s 桌面进程开始加载、动画盖住等待过程，整体进桌面时间与现在相近。
- 回滚：删除 `/data/local.prop` 里的 `debug.sf.nobootanimation=1` 即恢复原“智能车载”开机动画（或删除整个文件；原文件不存在，是本次新建的）。

---

## 4. 桌面与“开机跳转”问题

### 4.1 原桌面与替换

- 原厂默认 HOME：`com.android.launcher3/org.cyanogenmod.trebuchet.CustomHomeLauncher`（Android 4.4 Launcher3/Trebuchet，车机定制 `LauncherConfigInit`：5 列、Hotseat 带标题、天气 widget、`default_workspace.xml` 放收音机/媒体/全部应用/蓝牙/导航快捷方式；`AllAppInfo` 把任何 MAIN+HOME intent 映射为 `APP_ID_Home=131072`）。
- 用户自制 NiSA 桌面 `io.github.ybshayu.ns`（HomeActivity 声明 MAIN+LAUNCHER+HOME+DEFAULT）：
  - 先 `adb install` 装了 v2.0.0（3,655,244 B）；后用户自己用 U 盘里的 `NisaLauncher_v2.0.1.apk`（3,659,343 B，md5 `51447bba16a59d6fbcdcaeffc2cd3ae2`）升级到 v2.0.1（`/data/app/io.github.ybshayu.ns-2.apk`）。
  - 执行 `pm disable com.android.launcher3`（禁用原桌面），使 NiSA 成为唯一 HOME；`am start -a MAIN -c HOME` 验证启动成功，日志 `Car-ActivityController ... isHome=true`。
  - 注意：NiSA 自身 `RkPlatform.factoryBoot()` 在 `SDK_INT==19 && Build.DEVICE==rkpx3` 返回 true，因此它的 `BootReceiver` 与 `HomeActivity.bootReassertTask` 在这台车机上被主动禁用；不能依赖它自己开机回前台。

### 4.2 开机自动跳转根因（日志实证）

- MCU 会记住熄火前最后音源，开机初始化（约 20s，紧跟 `onMcuKey:143 POWER_ON` 之后）通过 `onMcuAppChange(appId, type)` 通知 CarService 自动进入该音源：
  - 最后是 **BT(65537)**：`onMcuAppChange:BT, enter=EnterByExit` → CarService `AppStack.enterSource` → `START u0 {flg=0x10000004 cmp=android.car.app.bt/.BtMain}`，蓝牙页盖住桌面；
  - 最后是 **GPS(262144)**：按持久化键 `set..system.gps_app#` 启动导航应用；本机该键为 `com.autonavi.amapauto/com.autonavi.auto.remote.fill.UsbFillActivity`（高德车机版），高德随后自己起 `MainMapActivity`；
  - 最后是 **EmptySource/本机音源(65539)**：`onMcuAppChange:EmptySource` → `enterSource` 因 `notActivity` 不启动任何页面 → 桌面保持。
- 实测：
  - 禁用动画首轮：NiSA Home 在 [19.095s] 恢复，[20.397s] `onMcuAppChange:BT`，[20.402s] BtMain 启动；[20.479s] 按导航键 47 → GPS/高德启动（导航键链路本身正常）；按 HOME(155) 可回桌面。
  - 用户安装 NiSA 2.0.1 后，日志出现 `onRequestEnterApp:EmptySource, reason=NiSA`（Nisa 切到本机音源），随后一次开机 MCU 上报 EmptySource，桌面无跳转。
- “本机音源”含义：`EmptySource`（ID 65539）不打开任何原车音源页，停留在 Android 桌面；CarService 会向 MCU 发 `enterEmptySource`，MCU 记住它后下一次开机也不会拉起蓝牙/高德。

### 4.3 开机防跳转脚本（最终已部署并重启验证）

- `/data/local/g`（1105 B，root:root 0755，内容同 `scripts/car_boot_guard.sh`），由 `/data/local.prop` 的 `car.run_root=/system/bin/sh /data/local/g` 在开机约 3.5s 通过 init `run_root` 服务以 root 启动。
- 逻辑（只在开机阶段工作，之后完全退出）：
  - 轮询 `dumpsys activity activities` 的 `mResumedActivity`，最长 75 秒；
  - 若 top 匹配 `android.car.app.bt`、`android.car.app.radio`、`android.car.app.video`、`android.car.app.media`、`android.car.app.gps`、`com.autonavi.amapauto`（且发生在开机阶段），立即：
    1. `am start --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME -f 0x10000000`（切回默认桌面 NiSA）；
    2. `am broadcast --user 0 -a android.car.action.ENTER_EMPTY_SOURCE`（切本机音源，令 MCU 记住空音源）；
  - 退出条件：`sys.boot_completed=1` 且已见过 NiSA 且 uptime ≥ 50s，或 uptime ≥ 75s；之后不再干预按键/音源切换；
  - 日志 `/data/local/g.log`（0644）。
- 验证：2027-01-02 重启后 `/data/local/g.log` 记录 `start 3.46` → `done up=50`，无 `guard` 行（本次 MCU 上报 EmptySource，无跳转）；`ENTER_EMPTY_SOURCE` 广播接口单独验证返回正常。若以后熄火前停在蓝牙/高德，下次开机会看到 `guard up=... top=...` 自动切回。
- 依赖文件/回滚：
  - `/data/local.prop` 最终两行：
    ```
    debug.sf.nobootanimation=1
    car.run_root=/system/bin/sh /data/local/g
    ```
  - 关闭防跳转而保留禁动画：删掉 `car.run_root` 行和 `/data/local/g`；恢复开机动画：删掉 `debug.sf.nobootanimation` 行；恢复原桌面：`pm enable com.android.launcher3`，按需卸载 `io.github.ybshayu.ns`。

### 4.4 导航键与异常重启记录

- 用户反馈过一次“按导航键不跳转，随后恢复”。日志显示 `onMcuKey:47=C_KEY_GPS` 正常触发 `onRequestEnterApp:GPS` 并启动高德（`UsbFillActivity` → `MainMapActivity`），未见导航功能被改动；怀疑只是开机初始化阶段时序。后续实测正常。
- 异常重启：调试期间有一次在 ShellServer 命令执行中突然黑屏并自动重启。前一轮日志在 uptime 约 570s 处直接中断（最后一行是 MCU CAN 帧），**没有 Android 关机/重启命令、FATAL EXCEPTION、Watchdog 等记录**，属于突然复位而非 Android 正常重启；当时开启了 `persist.car.mcu_debug` / `mcu_cmd_debug` / `mcu_raw_cmd_debug` / `activity_debug` / `persist.car.save_log`（逐字节记录 3Hz 左右的 MCU 帧并持续写 `/data/log/log.txt`），同时频繁发命令。之后已全部设 false；关闭后多次开机运行稳定。根因未最终确认，倾向调试负载或车机供电/MCU 复位；`init.car.rc` 中停止 save_log 的触发词拼成了 `persist.car.save_log=fase`，关闭属性后当次仍在运行的 `save_log`/`logcat` 要重启才会停。
- 调试日志痕迹：`/data/log/log.txt` 保存了 3 轮开机的 logcat（含旧 boot 尾部），`/data/local/g.log` 只保留防跳转日志；不要长期保持 raw MCU 调试开关。

---

## 5. 最终成品改动清单（车机）

| 项 | 内容 | 文件/状态 |
|---|---|---|
| 禁用开机动画 | `/data/local.prop` 写入 `debug.sf.nobootanimation=1` | 日志有效；黑屏等待 ~23s 属正常 |
| 开机防跳转 | `/data/local/g`（1105 B，0755）+ `/data/local.prop` 增加 `car.run_root=/system/bin/sh /data/local/g` | 开机 root 运行；已验证 `start 3.46 → done up=50` |
| 桌面替换 | 用户自制 NiSA `io.github.ybshayu.ns` v2.0.1 已安装；禁用原 `com.android.launcher3` | `pm disable com.android.launcher3`；NiSA 为唯一 HOME |
| root 状态 | 无持久 telnet/5555；ShellServer 23456 手动打开；必要时广播开 adb 5555 root 或 `car.run_root` 触发 root 命令 | 未改 `/system`；只改 `/data/local.prop`、`/data/local/g`、包管理禁用状态 |
| 调试开关 | `persist.car.mcu_debug`、`mcu_cmd_debug`、`mcu_raw_cmd_debug`、`activity_debug`、`persist.car.save_log` 均 false | 关闭后重启生效；避免再次长时间开启 |
| 辅助脚本 | `scripts/car_fetch.py`、`scripts/car_boot_guard.sh`、`scripts/sh_tool.py` | 见 `scripts/README.md` |

---

## 6. 本地研究产物（PC，`6937cece/`）

- `car_work/车机接口使用说明.md` → 本仓库 `docs/15-rkpx3-interfaces.md`
- `car_work/car_fetch.py` → `scripts/car_fetch.py`
- `car_work/jadx/`：framework、services.jar、carService、carCanbus、carMediaEx、carRadio、carBT、GocSdk、carLauncher3、carVideo、carGpsLoader、carAudioSetting、carFactorySetting、carSpecialSetting 等反编译源码
- `car_work/boot/rootfs/`：init、init.rc、init.car.rc、build.prop、bootanimation 二进制、tuobu_android.zip 及抽帧
- `car_work/NisaLauncher_v2.0.1.apk`（用户自制应用副本，不纳入版本库意义不大，仅本地留档）
- `car_work/manifests/summary.txt`、`props.txt`、`ps.txt`、`dev.txt`、`unixsock.txt`、`binder.txt` 等运行期快照
- `car_work/车机接口使用说明.md` 已做敏感词清理（面向接口使用者的版本）；`docs/14` 为技术与探索记录，含 root/MCU 细节。

---

## 7. 时间线（2027-01-02）

1. 用户提供车机 `192.168.43.107:23456` ShellServer，开始只读探索系统/服务/节点。
2. 拉取并分析车机系统 APK 与 `framework.jar`、`services.jar`；整理 binder `car` 接口、DataManager、provider、广播、按键、CAN/MCU/GOC/GPS/视频/车载数据，形成 `车机接口使用说明.md`（后 `docs/15`）。
3. 调研开机动画：`persist.car.bootanimation` + `/data/system/bootanimation.zip`（tuobu 动画）；反汇编 `bootanimation` 确认 `debug.sf.nobootanimation` 开关与优先级；确认 `/data/local.prop` 被 init 加载，写入 `debug.sf.nobootanimation=1`。
4. 发现 CarService `SET_SYSTEM_PROP` 广播可设属性 -> 开 adb 5555 获 root；发现 `car.run_root` 触发 root `run_root` 服务；确认普通应用 `su` 被拒。
5. 用户用 U 盘/ADB 安装自制 NiSA 桌面并升级到 2.0.1；执行 `pm disable com.android.launcher3`，NiSA 成唯一 HOME。
6. 分析开机跳转日志：MCU 开机约 20s 恢复最后音源（BT / GPS→高德 / EmptySource），导致桌面被盖；确认 EmptySource 语义。
7. 编写并部署 `/data/local/g` 防跳转脚本 + `car.run_root` 开机钩子；中途曾因调试日志负载/未知原因黑屏重启一次（未定根因），关闭所有调试开关并简化操作。
8. 用户重启验证：日志显示 `BootAnimation: boot animation disabled`，NiSA 19s 启动，MCU 上报 EmptySource 无跳转，`g.log` 记录 `start 3.46` → `done up=50`；确认防跳转、禁动画、桌面替换完成。
