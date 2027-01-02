# scripts/

实验用辅助脚本（Python / Shell）。**使用前注意修改 `HOST` / IP**（不同设备网段不同）。

| 文件 | 适用设备 | 用途 |
|---|---|---|
| `tv2345.py` | 乐视电视（X3-43/S50 Air/X3-50） | 核心：telnet 2345 root shell 客户端（IAC 处理、哨兵 `@@@D2@@@`、输出清洗）；`run(cmd, wait=, host=, port=)`；X3-43/S50 Air 默认 `192.168.0.x:2345`，X3-50 用 `host="192.168.1.96"` |
| `tv_fetch.py` | 乐视电视（X3-50 探索期） | 通过 ShellServer 23456 原始字节拉文件到 PC（Git Bash 需 `MSYS_NO_PATHCONV=1`） |
| `rsh.py` | 乐视电视 | 另一个 telnet 客户端封装，长连接 |
| `chk.py` | X3-43 | 检查 Aerial 进程/禁用状态等 |
| `lookpk.py` | X3-43 | 查 package-restrictions 中指定包的记录 |
| `verify3.py` | X3-43 | 校验 package-restrictions 修改结果 |
| `fixpref.py` | X3-43 | 早期修改 package-restrictions.xml 的脚本（仅供参考，现应走 pm 命令，不要手改） |
| `diff_apps.py` | X3-43 | 对比设备/slim 固件应用清单 |
| `sh_tool.py` | X3-50 / rkpx3 车机 | 通用 TCP shell 客户端（`Shell(host, port).run(cmd, wait)`），主要用于 ShellServer 23456 |
| `car_fetch.py` | rkpx3 车机 | 通过车机 ShellServer `192.168.43.107:23456` 拉文件到 PC（默认 HOST 为车机） |
| `car_boot_guard.sh` | rkpx3 车机 | 开机防跳转守护脚本原件（放设备 `/data/local/g`，由 `/data/local.prop` 的 `car.run_root=/system/bin/sh /data/local/g` 开机以 root 启动；只在开机阶段生效） |
| `x350_persist.py` | Letv X3-50 | 生成/上传/安装 A/B/C 持久化套件（依赖本地 `x350_work/` 文件，当前版本路径见 docs/13） |
| `x350_backup.py` | Letv X3-50 | 早期文件级备份脚本（U 盘全分区备份脚本见 docs/13 与 `x350_work/persist/do_backup.sh`） |

注意：
- 电视上存在“秒杀进程”机制，长任务请用 `busybox setsid busybox sh -c '...'` 后台执行（见 docs/08、docs/12、docs/13）。
- rkpx3 车机 `am broadcast` 必须加 `--user 0`；`car.run_root` 属性值要短（长命令走 adb root）；调试日志开关不要长期开启。
- 不要包含签名密钥/APK/分区镜像；脚本仅为研究便利留档。
