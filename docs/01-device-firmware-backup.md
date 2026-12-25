# 01 设备、分区与备份

## 1. 设备信息

| 项 | 值 |
|---|---|
| 型号 | Letv X3-43（`ro.product.model=Letv X3-43`，`ro.letv.product.name=S243F`） |
| 平台 | MStar Napoli（`mstarnapoli`，platform 日志 `6A918`），`mstar_mci.0` |
| 系统 | Android 4.3 / API 18，userdebug（`ro.debuggable=1`），SELinux Disabled |
| 内核 | Linux 3.1.10，armeabi-v7a |
| 版本 | `V2202RCN02C080080B07241S` / `8.0.080S_0724`（2019-07-24 构建） |
| 输入 | 遥控器（`/dev/hidraw*`）、U 盘（exFAT → `/mnt/usb/sda1`） |

## 2. 分区（`/dev/block/platform/mstar_mci.0/by-name/`）

| 分区 | 典型大小 | 内容 |
|---|---|---|
| MBOOT (p1) | 3MB | MStar 引导 |
| MPOOL (p2) | 2MB | 引导内存池参数 |
| factory1/2 (p3/p4) | 32MB | 出厂参数 |
| misc (p5) | 512KB | BCB |
| recovery (p6) | 8MB | 恢复模式 |
| boot (p7) | 4MB | 内核 + ramdisk（init.rc） |
| RTPM (p8) | 256KB | 厂商参数 |
| system (p9) | 512MB | 系统（ext4） |
| fastplay (p10) | — | 广告缓存 |
| cache (p11) | — | 缓存 |
| tvservice (p12) | 60MB | TV 服务（含我们放的 su / kdm_hook.sh） |
| tvconfig (p13) | 32MB | 配置/证书/HDCP；含 `video.ts` 开机视频 |
| tvdatabase (p14) | 8MB | 数据库 |
| tvcustomer (p15) | 16MB | 客户定制 |
| userdata (p16) | ~5.6GB | /data |

## 3. 备份（不在仓库内）

- PC 侧：`backup/` 约 **709.75MB**（12 个分区镜像 + `system_2019_512M.img` + `备份说明.md` + `extracted/device_bootvideo_lerong.ts`）
- 设备侧：`/data/local/backup/`（12 个 img + `pr.xml.bak` + `appdaemon/` 原始配置 + `fastplay/` 原件 + `lekids_update_5.7.8.1.apk`）
- 关键 md5：
  - `system_2019_512M.img` 536,870,912 B `7034dfdc665312959acb97cb2f182c85`
  - `tvservice.img` 62,914,560 B `65ae2efb54b9b9c4f41bde43318f5a7c`
  - `tvconfig.img` 33,554,432 B `5084a2de4dce626ee5d7e55c72f8e26f`
  - `boot.img` 4,194,304 B `0322e53da706874b8af9195d5eb6ac18`
  - `recovery.img` 8,388,608 B `0fe2ec4814e73edc372c4a43c3015abe`
  - 其余见 `legacy/备份说明.md`
- 还原示例：`busybox dd if=.../system_2019_512M.img of=/dev/block/platform/mstar_mci.0/by-name/system bs=64k`（写前 md5 校验、勿断电、写块设备用 `bs=64k`）。

## 4. 2024“涛版”固件对比（非设备现行系统）

从桌面 `涛版_s40air_s50air_s43air_x3-40_x3-43_20240407/` 的 `原厂/LetvUpgrade.bin`(565MB) 与 `极简版/LetvUpgrade.bin`(258MB) 自写工具解出 `orig_system.img`(461MB) / `slim_system.img`(402MB)：

- 1214 个同名文件中 **1213 个内容完全一致**，唯一差异是 `/build.prop`（新增 `ro.build.romoutmodel=ls`，未找到读取方）
- 极简版删 39 个文件：BootAdManager、LeVideo(26MB)、T2Launcher(8.8MB)、LeStore、LeSo、LePay、LetvBrowser、Stv* 等一批 + `/plugin` 下 4 个乐视插件
- 新增 4 个：`T2Launcher_1.0.apk`（1.1MB，包名 `com.stv.launcher`，HOME+LAUNCHER）、`UsbService.apk`、`dbscjs.apk`、`dbyszm.apk`
- 结论：涛版的“精简”= 换桌面 + 删应用，不动 framework/init.rc。极简版 `tvconfig` 中 `video.ts` 也是 0 字节（说明截断开机视频是通用做法）。
- 提醒：这是**2024 年固件**；设备现行是 2019 版系统。利用它做离线对照，但具体组件版本以设备实测为准。
