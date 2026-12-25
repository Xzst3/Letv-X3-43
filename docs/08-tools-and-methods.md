# 08 工具、方法与踩坑记录

## 1. 离线分析固件镜像

- `rom/ext4.py`：纯 Python ext4 只读（superblock/inode/extents）；注意**目录 inode 也走 extents**（初版只判普通文件读到全 0）。用法：`python ext4.py <img> "/"` 浏览。
- `rom/lzop.py` / `extract_system.py` / `extract_orig.py`：MStar 固件包内 system 的 lzop 分段：**块长度大端**、**每块前 4 字节校验（未压缩块也有）**、flag 0x0e 等私有位。
- 从 `LetvUpgrade.bin` 解出：`orig_system.img`(461MB)/`slim_system.img`(402MB)、`*_tvconfig.img`。
- 2024 固件 / 设备分区的差异见 `01`、`legacy/备份说明.md`。
- 从 2019 备份镜像提取 APK/JAR：`backup/system_2019_512M.img`（精确对应设备系统）用 `ext4.py` 读 `/app/...`、`/framework/...` 到 `rom/dev2019/`（GlobalSetting、StvScreenSaver、services.jar、SignalSourceManager、MTvSettingFactory/UI 等）。

## 2. 反编译工具链

- jadx：`jadx -d <out> <apk/jar>`；apktool：`apktool d -f <apk> -o <dir>`（查 smali 再 `apktool b`）。
- 系统 APK 签名：`META-INF/CERT.RSA` 可 `keytool -printcert` 看主体；平台签名拿不到私钥（deskplatform 是 `lilei` 非 AOSP testkey）。`com.stv.lekids` 的 clone 由用户用自备 key 签名。
- 大 APK/JAR 反编译：services.jar 1.5MB 可 jadx；偶发 MarkFinallyVisitor NPE 可忽略。
- 关键反编译产物（本地工作区，未入仓库，体积大）：`rom/daemon_src`（appdaemon）、`rom/dev2019/{gs_jadx,ss_jadx,services_jadx,ss_manifest,sig/ssm_jadx,...}`、`launcher/aerial_jadx`、`launcher/aerial_smali`。

## 3. 与电视交互：telnet 2345 root shell

- `scripts/tv2345.py`：连 `IP:2345`，处理 telnet IAC，发送命令 + 哨兵 `echo @@@D2@@@` 读回。**把 HOST 改成自己电视 IP**。
- 2345 是 kdm 钩子起的 `busybox telnetd -l /system/bin/sh`，**uid 0 全能力**（CapBnd/CapEff=ffffffffffffffff）。
- adb 5555（uid 2000）+ `/tvservice/su` 也可用，但能力受限（无 CAP_SYS_ADMIN / CAP_DAC_OVERRIDE）。

## 4. “秒杀进程”现象与绕过（重要）

- 该电视存在厂商进程杀手（日志 `ActivityManager-Killer: Skip top app ...`）：存活超过 ~1s 的后台/命令行进程（含 telnet shell、`pm`、`am`、`sleep`、`dd`）会被杀；前台应用切后台 0.7–2s 也被 `force-stop`（连 SYSTEM uid 的 `com.stv.voice` 也被杀 ⇒ 不是普通白名单）。
- **绕过**：`busybox setsid busybox sh -c '<cmd>' > /data/local/tmp/x.log 2>&1 &` 脱离会话后长任务存活：
  - `setsid dd` 可完成 512MB dump；`setsid pm install/uninstall`、`setsid pm disable/enable`、`setsid am start`、`setsid httpd`、`setsid grep` 均成功
  - 因此：telnet 操作尽量**单条、无引号、无管道、<1s**；长任务一律 setsid + 写文件再读。
- `am force-stop` 当前桌面（HOME）后 AMS 会立刻重拉 home，给人“没生效”的错觉；设置类修改要先写文件再 force-stop，让重拉的新进程读到新值。
- **不要注入 `KEYCODE_POWER(26)`**：在睡眠/待机态会走 ShutdownThread 真关机。

## 5. 文件/权限/属性注意

- `chattr +i`：用于 `/data/data/com.stv.appdaemon/shared_prefs/Launcher.xml`（防 appdaemon 改写）、`/fastplay` 等。改前 `chattr -i`；`lsattr` 可看（`-----i--A----`）。
- `pm disable` 组件级会记录在 `/data/system/users/0/package-restrictions.xml`（**不要手改该文件**，PMS 会重写；走 `pm` 命令）。
- `pm install`/`uninstall` 在 adb shell/su 会被杀或段错误；**只有 2345 root shell 里**（setsid）能成功。
- 复制 APK 到 `/data/local/tmp` 后必须 `chmod 644`（否则安装器报 `zipro: Unable to open zip: Permission denied`）。
- `persist.*` 属性放在 `/data/property/`；`persist.letv.debuggable=1` 触发 init.rc 启动 adbd。
- 日志：`/data/Logs/Log.0/logcat.log`（当前启动）+ 启动时旧目录轮转为 `Log.1/logcat.log*`（5MB 轮转）；`logcat -d -b events` 有 `boot_progress_*`。**grep 5MB 日志要用 setsid 后台写文件**，否则被杀。
- 时间：开机早期 RTC 为 1970，之后 NTP 才校准；分析启动用 `boot_progress_*` 的 uptime ms 更准。
- 防火墙/网络：本机局域网为 192.168.x.x；远程文件传输可用 `busybox httpd -p 8080 -h /data/local/tmp`（需 setsid）。
- 备份说明：`legacy/备份说明.md` 含 12 个分区 md5 与还原 dd 命令（还原是高风险操作，先校验 md5，勿断电）。
- 不可碰：`/tvconfig/config/certificate`、`HDCP_Key`、`factory*/device.ini`、`tvdatabase/Database`、boot/MBOOT/ENV/分区表。

## 6. 本次仓库所带脚本/代码

- `scripts/`：`tv2345.py`（核心 telnet 客户端）、`rsh.py`、`chk.py`、`lookpk.py`、`verify3.py`、`fixpref.py`、`diff_apps.py`（均为实验用，含本地 IP/设备路径，按需改）
- `exploits/`：`exploit.c`（CVE-2013-6282 实际使用版本）、`su.c`（app 谱系 su 处理）、`kdm_hook.sh`（开机 root 钩子母本）
- `legacy/`：`RESCUE.md`（改动/风险/回滚/9 节最新状态）、`备份说明.md`（备份清单/还原/改动清单）
