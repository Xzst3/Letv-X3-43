# 01 设备与访问端口总览

> 本仓库覆盖 4 台自有设备：3 台乐视电视（X3-43 / S50 Air / X3-50）和 1 台 rkpx3 车机。
> 只列最终仍在使用或用于研究的访问方式；探索期临时装过的 telnetd 类应用单独标注（已卸载的**不算最终成品改动**）。

## 1. 一览表

| 设备 | 型号 / 系统 | 设备 IP | 最终访问端口（持久/常用） | 探索期临时入口 / 备注 |
|---|---|---|---|---|
| Letv X3-43 | Android 4.3 / `mstarnapoli` / `V2202RCN02C080080B07241S` | `192.168.0.106` | `2345` root telnet；`5555` adb（uid 2000 shell + `/tvservice/su`） | `23456` `com.waxrain.telnetd`（仅初始拿 shell/提权用，**已卸载**） |
| Letv S50 Air | 同 X3-43 固件 | `192.168.0.104`（当时 PC `192.168.0.105`） | `2345` root telnet；`5555` adb（uid 2000 + `/tvservice/su`） | `23456` `com.waxrain.telnetd`（**已卸载**） |
| Letv X3-50 | Android 5.0.1 / `X3_50` / `V2301RCN02C080080B06141S` | `192.168.1.96`（当时 PC `192.168.1.115`） | `2345` root telnet；`5555` adb（uid 2000） | `23456` `com.stv.shellserver`（探索期入口，需前台、重启不自启，**非最终依赖**） |
| rkpx3 车机 | Android 4.4.4 / `rkpx3` / eng `KTU84Q` | `192.168.43.107`（当时 PC `192.168.43.52`） | `23456` ShellServer（普通应用 uid 10063，**重启后需手动打开应用**）；`5555` adb（临时开启，adbd 为 root） | root 还可用 `car.run_root` 属性触发 init `run_root` 服务（开机由 `/data/local.prop` 自动执行 `/data/local/g`） |

> 电视侧 IP 会随家庭网络变化；换网络后以路由器/电视设置里显示的 IP 为准，端口不变。

## 2. 各部设备如何启动 / 连接端口

### 2.1 Letv X3-43 / S50 Air（同固件）

- 电视开机后自动具备，无需手动开端口：
  - `2345`：kdm 开机钩子（`/tvservice/kdm_hook.sh` + `/data/media/kdmConfig/upgrade/update.sh`）启动 `busybox telnetd`，`uid=0(root)` 全能力。
  - `5555`：`/data/property/persist.letv.debuggable=1` + `persist.adb.tcp.port=5555` 让 init 启动 adbd，`uid=2000(shell)`；`/tvservice/su` 可在 adb shell 里 `su -c` 到 uid 0（能力受限）。
- 连接：
  ```sh
  # root telnet（PC 脚本，注意改 HOST 或用 host 参数）
  python scripts/tv2345.py "id"          # 默认 192.168.0.106:2345
  # 或 PuTTY Telnet <电视IP>:2345（无密码）

  # adb（Git Bash 先 export MSYS_NO_PATHCONV=1）
  D:/Programs/LDPlayer9/adb.exe connect 192.168.0.106:5555
  D:/Programs/LDPlayer9/adb.exe -s 192.168.0.106:5555 shell
  ```
- 探索期 `23456`（`com.waxrain.telnetd`，uid 10022/10023）只用于最初拿普通 shell 并跑 CVE-2013-6282 exploit；持久化完成后已 `pm uninstall com.waxrain.telnetd`，最终成品不再依赖它。
- 注意：tv 上存在“秒杀进程”机制，长任务需 `busybox setsid busybox sh -c '...'` 后台执行再读日志；不要注入 `KEYCODE_POWER(26)`；重启由用户手动操作。

### 2.2 Letv X3-50

- 开机后自动具备（A/B/C 持久化已部署）：
  - `2345`：kdm 钩子 `/data/local/qoder_hook.sh`（启动 `busybox telnetd -l /system/bin/sh -p 2345`，同时 `mount -o bind /data/local/empty_video /tvconfig/video.ts` 屏蔽开机视频，5s 自续期）；`uid=0(root)`，`CapEff=CapBnd=0000001fffffffff`。
  - `5555`：`/data/property/persist.letv.debuggable=1` 触发 init 启动 adbd（uid 2000 shell）。
- 连接：
  ```sh
  # root telnet（脚本默认 HOST 是 192.168.0.106，用时要传 host）
  python scripts/tv2345.py "id"   # 代码里 run(cmd, host="192.168.1.96", port=2345)

  # adb
  adb connect 192.168.1.96:5555
  adb -s 192.168.1.96:5555 shell
  ```
- 探索期 `23456`：`com.stv.shellserver`（纯 Java TCP → `/system/bin/sh`，uid 10014）仅在应用前台时监听，重启不自启；用于最初拿 shell + 跑 Dirty COW。持久化完成后最终不依赖它。
- 一键重装 root（恢复套件 C）：`adb -s 192.168.1.96:5555 shell sh /data/local/tmp/reroot.sh`（内部 `dirtycow` 覆盖 `cpu_dvfs_scaling.sh` 页缓存 + `setprop ctl.start cpudvfsscaling`，随后恢复原脚本）。
- 严禁 `blockdev --setrw` / 对 `/system`、`/tvservice`、`/tvconfig` remount rw（曾导致死机）；只写 `/data` 或 U 盘。

### 2.3 rkpx3 车机

- `23456` **ShellServer**：`com.stv.shellserver`（普通应用，uid `10063(u0_a63)`，无 root）：
  - 重启后不会自动监听，需要在车机上手动打开一次 ShellServer 应用；
  - 连接：TCP `192.168.43.107:23456`；客户端见 `scripts/sh_tool.py`、`scripts/car_fetch.py`；
  - 该应用自己的数据目录 `/data/data/com.stv.shellserver/files` 初始不存在，可由其 shell 执行 `mkdir -p` 创建。
- `5555` **ADB TCP（临时，非持久）**：重启后不保留，需要时通过 ShellServer 发 CarService 广播打开：
  ```sh
  am broadcast --user 0 -a android.car.action.SET_SYSTEM_PROP --es key service.adb.tcp.port --es value 5555
  am broadcast --user 0 -a android.car.action.SET_SYSTEM_PROP --es key ctl.restart --es value adbd
  # 然后 PC：
  adb connect 192.168.43.107:5555
  adb -s 192.168.43.107:5555 shell id   # uid=0(root)（adbd 自身是 root）
  ```
  - `am broadcast` 必须带 `--user 0`，否则 Android 4.4 报 `INTERACT_ACROSS_USERS`；
  - adb push/install 很慢且容易 offline；批量文件优先用 ShellServer 通道。
- **root 通道（车机）**：
  - 普通应用 uid 10063 直接运行 `/system/xbin/su` 会被拒（`/system` 挂 nosuid；Superuser 管理应用未装）。
  - `car.run_root` 属性 → init `on property:car.run_root=*` → `restart run_root` 服务（`/system/bin/run_root` 以 root 执行 `$arg`，stdout 到 `/dev/ttyConsole`）。运行时可通过 ShellServer 发广播：
    ```sh
    am broadcast --user 0 -a android.car.action.SET_SYSTEM_PROP --es key car.run_root --es value '<短命令>'
    ```
    属性值要短（实测 ~61 字符的命令可用；较长命令/含空格复杂命令建议直接走 adb root 写文件）；不要用它跑常驻/阻塞命令。
  - 开机自动 root 钩子：`/data/local.prop` 里 `car.run_root=/system/bin/sh /data/local/g` 让 `/data/local/g`（开机防跳转脚本）每次开机以 root 运行；详见 `docs/14-rkpx3-car.md`。
- 注意：不要开 `persist.car.mcu_debug` / `mcu_cmd_debug` / `mcu_raw_cmd_debug` / `activity_debug` / `persist.car.save_log` 长时间调试（会大量写 `/data/log/log.txt`）；一次黑屏突然重启发生在调试日志开启期间，原因未完全确认，平时保持全关。`persist.car.save_log` 的停止触发器在 `init.car.rc` 里拼成了 `=fase`，关闭后需重启才停掉当时正在跑的 save_log。

## 3. 各设备详细文档

- X3-43：`docs/02`~`docs/11`
- S50 Air：`docs/12-s50air.md`
- X3-50：`docs/13-x3-50.md`
- rkpx3 车机：`docs/14-rkpx3-car.md`（研究/改造记录）、`docs/15-rkpx3-interfaces.md`（接口使用说明）
