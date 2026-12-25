# 02 无 ADB 入口 → 提权 → 持久 root / adb

## 1. 起点：8.0.080S 稳定版没有 ADB 调试入口

- 该 2019 版系统的设置界面里**没有 ADB/调试 开关**（固件把相关入口去掉了）。
- `/system/bin/adb`（v1.0.31）只有客户端，不能当 adbd 用；`service.adb.root` 路线也排除：
  - `/sbin/adbd` 未编 `ALLOW_ADBD_ROOT`（重启后仍 uid 2000，`CapBnd=fffffff0000000c0`）
  - init.rc 没有 `on property:service.adb.root=1` 触发器
  - `check_control_perms` 只放行 AID_SYSTEM/AID_ROOT，shell 不能 `setprop ctl.start adbd`
- 普通应用域（u0_a23）的 `CapBnd=fffffff000000000`，缺 `CAP_SETUID(7)`/`CAP_SETGID(6)`：
  - 即使有 `setuid` 位文件，`setuid(0)` 可成功（euid 0）但 capabilities 为空 → `setgid(0)` 返回 EPERM。
  - `/system/xbin/su` 在 app 谱系中报 `setgid: Operation not permitted`。
- 另排查过 SUID `tcpdump 3.9.8`：无 `-z/-Z` 选项，旧 CVE 已修，无可用代码执行路径。

## 2. 进入 shell：第三方 telnetd 应用（当时的临时通道）

- 安装 `com.waxrain.telnetd`（v3.0.9），在 23456 端口提供 shell（用户 `u0_a23`）。
- 应用内 ADB/SUMODE 开关无效（无法执行 `start adbd`），仅用于拿 shell。
- 后续持久化完成后该应用已 `pm uninstall com.waxrain.telnetd`（23456 消失），现在通道是 adb 5555 与 telnet 2345。

## 3. 提权：CVE-2013-6282（ARM `get_user`/`put_user` 缺陷）

- 公开 exploit 来源：`timwr/cve-2013-6282`（基于 `fi01/libput_user_exploit`），本仓库 `exploits/exploit.c` 即实际使用版本。
- 编译：Android NDK r10e，`arm-linux-androideabi-gcc --sysroot=<NDK>/platforms/android-16/arch-arm`，产物 ~23KB ARM ELF。
- 投递：U 盘 → `/data/data/com.waxrain.telnetd/files/exploit` → `chmod 755` → telnet 里执行。

### 3.1 漏洞原理（按 exploit.c 实现）

内核 ARM 架构 `__get_user`/`__put_user` 未做地址范围校验（`access_ok` 缺失），导致内核会信任用户传进来的“指针”并按内核权限读写。exploit 利用此构造：

1. **任意内核读（逐字节）**：`socket(AF_INET, SOCK_STREAM)` → `setsockopt(SOL_IP, IP_TTL, (void*)addr, 1)` → `getsockopt(IP_TTL, &byte)`，把任意地址 1 字节读出来。
2. **寻找内核符号**：从 `0xc0800000` 起按页扫描，匹配 kallsyms 头特征（`0xc0008000` 等）定位 `kallsyms_addresses`，用自带的 kallsyms 解析解出 `prepare_kernel_cred`、`commit_creds`、`ptmx_open`、`tty_init_dev`、`tty_release`、`tty_fasync`、`ptmx_fops`（找不到 fops 时用 `ptmx_open` 内的相对跳转指令反推 `ptmx_fops`）。
3. **任意内核写（逐字节）**：`pipe()` 中先写入 N 字节，再 `ioctl(pipefd[0], FIONREAD, (void*)(addr+i))`，内核会把“可读字节数”这个 int 写到传入指针（即任意内核地址），一次写 4 字节中的 1 字节（写 0 字节时直接调 ioctl 写 0）。
4. **覆盖函数指针**：把 `ptmx_fops + 0x38`（fsync 指针）改成进程内可执行函数 `obtain_root_privilege`（ARM 无 SMAP/PAN，内核可跳到用户映射代码）：
   ```c
   void obtain_root_privilege(void){ commit_creds(prepare_kernel_cred(0)); }
   ```
5. **触发**：`open("/dev/ptmx", O_WRONLY); fsync(fd); close(fd);` → 内核调用被改写的 fsync → 当前进程 cred 变成 root。
6. 之后 `getuid()==0`，默认 `system("/system/bin/sh -i")` 获得 root shell（`CapBnd/CapEff=ffffffffffffffff`）。

> 注：早期分析文档曾把它写成 “Pingpong / ping_recvmsg sin_port” 路径；以实际 `exploit.c` 源码为准，真正的原语是 `setsockopt(IP_TTL)` 读 + `ioctl(FIONREAD)` 写 + `ptmx_fops` 覆写。CVE-2013-6282 的官方描述是 ARM `get_user/put_user` 校验缺失。

## 4. 持久化（重启仍有效，均只动 /data 与 /tvservice）

### 4.1 adb 开机自启

```
/data/property/persist.letv.debuggable  内容 "1"     → 命中 init.rc: on property:persist.letv.debuggable=1 → start adbd
/data/property/persist.adb.tcp.port     内容 "5555"  → adbd 读该 persist 属性监听 TCP
```
结果：`adb connect <电视IP>:5555` 得到 uid 2000 shell（连续 4 次重启验证）。

### 4.2 全能力 root 通道（kdm 开机钩子）

- 机制：`/system/bin/kdmStart.sh`（init 启动，`user root`，class main）会循环执行 `/data/media/kdmConfig/upgrade/update.sh` 然后删除该目录。
- 钩子母本 `/tvservice/kdm_hook.sh`（权限 0755 root）；其副本写入 `/data/media/kdmConfig/upgrade/update.sh`：
  ```sh
  #!/system/bin/sh
  BB=/system/bin/busybox
  $BB uptime >> /data/local/qoder_hook.log 2>&1
  $BB telnetd -l /system/bin/sh -p 2345 >/dev/null 2>&1 &
  setprop ctl.start adbd
  setprop service.launcher.boot.ready 1
  ( $BB sleep 5; $BB mkdir -p /data/media/kdmConfig/upgrade; \
    $BB cp /tvservice/kdm_hook.sh /data/media/kdmConfig/upgrade/update.sh; \
    $BB chmod 0755 /data/media/kdmConfig/upgrade/update.sh ) >/dev/null 2>&1 &
  ```
- 结果：每次开机 telnet 2345 即 `uid=0 CapBnd=CapEff=ffffffffffffffff`，且 `update.sh` 5 秒后自我重建（重启实测两轮以上）。
- 2026-12-25 在钩子中增加 `setprop service.launcher.boot.ready 1`（master md5 `4d54b6e13f85818641e0d74eea379b83`，原版见 `hook/kdm_hook.sh.orig` 本地文件）：AMS `sendBootCompleted()` 必须等该属性，否则要等 90s 强制分支；实测 BOOT_COMPLETED 从 ~90s 提前到 systemReady 后 ~31s。
- 注意：脚本必须用 `/system/bin/busybox`（完整版 348 applet）；App 目录里那个 busybox 只有 8 个 applet，会失败。

### 4.3 `/tvservice/su`（给 adb shell 用）

- setuid-root（4755）的 su，放在 `/tvservice/su`（该分区开机 ro 但无 nosuid）。
- 从 adb shell（uid 2000）可得到 uid 0；但比 2345 的全能力 root 少 `CAP_SYS_ADMIN`/`CAP_DAC_OVERRIDE`（不能 mount、读不了 `system:system 660` 的块设备）——因为 adb 谱系 `CapBnd=...0xc0`（AOSP 给 run-as 保留的位）。
- `exploits/su.c` 说明了“app 谱系”的处理：`setgid(0)` 失败是预期（EPERM），只做 best-effort；直接 `setuid(0)`（euid 已 0 不需要 capability）后 exec。

## 5. 回滚

```
# 通过 2345 root shell：
rm -f /data/media/kdmConfig/upgrade/update.sh /data/property/persist.letv.debuggable /data/property/persist.adb.tcp.port
busybox mount -o remount,rw /tvservice; rm -f /tvservice/su /tvservice/kdm_hook.sh; busybox mount -o remount,ro /tvservice
```
