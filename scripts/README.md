# scripts/

实验用 Python 小工具，原本散落在工程根目录。**使用前请把 `HOST` 改成自己电视的 IP**（默认 192.168.0.106:2345）。

| 文件 | 用途 |
|---|---|
| `tv2345.py` | 核心：telnet 2345 root shell 客户端（IAC 处理、哨兵 `@@@D2@@@`、输出清洗）；`run(cmd, wait=)` |
| `rsh.py` | 另一个 telnet 客户端封装，长连接 |
| `chk.py` | 检查 Aerial 进程/禁用状态等 |
| `lookpk.py` | 查 package-restrictions 中指定包的记录 |
| `verify3.py` | 校验 package-restrictions 修改结果 |
| `fixpref.py` | 早期修改 package-restrictions.xml 的脚本（仅供参考，现应走 pm 命令，不要手改） |
| `diff_apps.py` | 对比设备/slim 固件应用清单 |

注意：本机存在“秒杀进程”机制，长任务请用 `setsid` 后台执行（见 docs/08）。
