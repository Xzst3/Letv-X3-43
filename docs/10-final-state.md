# 10 最终状态与回滚（2026-12-25）

## 1. 设备最终状态一览

| 项目 | 最终状态 |
|---|---|
| root 通道 | kdm 钩子（`/tvservice/kdm_hook.sh` + `/data/media/kdmConfig/upgrade/update.sh`，md5 `4d54b6e13f85818641e0d74eea379b83`）起 2345 全能力 root；`/tvservice/su`；adb 5555（persist 属性） |
| 钩子新增 | `setprop service.launcher.boot.ready 1` → BOOT_COMPLETED 从 ~90s 提前到 systemReady 后 ~31s |
| 桌面 | Aerial Lite clone `com.letv.lekids`（`Launcher.xml` launcher/bootlauncher=com.letv.lekids，chattr +i）；`/system/app/LeKids.apk → .bak`；旧 Aerial 已卸；原亲子更新版已卸 |
| 开机直启 Aerial | 4 个 HOME 入口组件禁用：`com.stv.appdaemon/.ui.DaemonActivity`、`com.stv.deskplatform/.ui.activity.ExternalJumpActivity`、`com.stv.litemode/com.stv.litehome.activity.HomeActivity`、`com.stv.guider/.activities.GuideActivity` |
| Aerial 设置 | `large_clock=true`、`screensaver_minutes=2`（屏保偶发竞态崩溃但保留不禁用）、`show_weather=true` |
| 开机广告 | `/tvconfig/video.ts` 截断为 0（试改名无效果，已改回原名）；`/fastplay` 清理并 chattr +i |
| 系统广告屏保 | `com.stv.screenflyter` 4 组件禁用 + 整包禁用 + 卸载更新版 |
| 自动熄屏 | `settings put system screen_off_timeout -2`（框架按 `Integer.MAX_VALUE`，永不超时） |
| 精简 7 包（卸更新 + 整包禁用） | `com.stv.reportlog`(StvLogReport)、`com.stv.screenflyter`、`com.stv.feedback`(问题反馈)、`com.le.lepay.tv`(乐购)、`com.letv.leso`(万象搜索)、`com.kuyun.common.androidtv`(酷云TV)、`com.stv.smartControl`(多屏看看) |
| 保留未动 | `com.tv.screenmaster`(电视屏幕大师)、`com.lap.devicescanner`(设备优化)、`com.letv.combine`(combine-player)、`com.letv.tvos.intermodal`(联运服务)、`com.stv.bootadmanager`(广告管理) 等 |
| 未做 | Dream 屏保 App、Aerial 屏保崩溃 smali 修复、OTA 防护 |

## 2. 2026-12-25 重启实测（优化前 → 优化后）

| 指标 | 上次(12-25 上午) | 本次(12-25) |
|---|---|---|
| boot_progress_start (zygote) | 7011 ms | 7761 ms |
| PMS system 扫描 | 10171→11409 ms | 10908→12187 ms |
| **PMS data 扫描耗时** | **~7.0 s** | **~5.6 s** |
| pms_ready | 18833 ms | 18288 ms |
| ams_ready | 20149 ms | 19607 ms |
| enable_screen | 21800 ms | 20754 ms |
| 进入 Aerial | DaemonActivity → jump → Displayed +1s587ms（START→显示 ~4.1s） | **直接 Displayed +2s780ms（无 DaemonActivity）** |
| BOOT_COMPLETED | ~90 s（强制分支） | **systemReady 后 ~31 s**（14:21:08.936 首次 sendBootCompleted → 14:21:40.294 `launcher boot 1, true` → 14:21:40.410 GlobalReceiver 收到） |

- 删 `video.ts` 试验：tvos 仍打印 `AdvertPlayerFinished start bootanimation`（阶段不变），已把文件名改回 `video.ts`（内容仍 0 字节）
- 7 包禁用后日志无异常；Aerial 屏保竞态崩溃（`a.T1.d ← a.M1.run`，`RejectedExecutionException`）为偶发，未再处理

## 3. 回滚命令

```sh
# 恢复 4 个 HOME 入口
pm enable com.stv.appdaemon/.ui.DaemonActivity
pm enable com.stv.deskplatform/.ui.activity.ExternalJumpActivity
pm enable com.stv.litemode/com.stv.litehome.activity.HomeActivity
pm enable com.stv.guider/.activities.GuideActivity

# 恢复 7 个被禁用的包（系统内置版仍在 /system；更新版已卸载）
pm enable com.stv.reportlog com.stv.screenflyter com.stv.feedback
pm enable com.le.lepay.tv com.letv.leso com.kuyun.common.androidtv com.stv.smartControl

# 恢复屏幕超时（4 分钟）
settings put system screen_off_timeout 240000

# 恢复钩子（去掉 boot.ready 行）：把 hook/kdm_hook.sh.orig 内容写回 /tvservice/kdm_hook.sh 与 /data/media/kdmConfig/upgrade/update.sh
# 恢复视频文件名（当前已是 video.ts 0 字节）

# 恢复桌面（如需）
#   chattr -i /data/data/com.stv.appdaemon/shared_prefs/Launcher.xml，改回 launcher=com.stv.deskplatform
#   mv /system/app/LeKids.apk.bak /system/app/LeKids.apk（rw remount）
#   重装原版 aerial-lite.apk
```

## 4. 适用性

- 同固件机型（如 S50 Air，家人机）包名/路径/组件一致，可直接复用本套思路。
