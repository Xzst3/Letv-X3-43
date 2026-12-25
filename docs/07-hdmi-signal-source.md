# 07 信号源直达与“开机进入 HDMI”

## 1. 信号源管理器直接切源（静态分析 2019 系统）

APK：`/system/app/SignalSourceManager.apk`，包名 `com.stv.signalsourcemanager`（`sharedUserId=android.uid.system`，`coreApp=true`），唯一入口 Activity `com.stv.signalsourcemanager.MainActivity`（`singleTask`，MAIN+MONKEY）。

调用链（反编译 `ssm_jadx`）：
- `SourceBase.onResume()` → `switchPort(getIntent(), false)` → `doSwitchPort()` 读 **`intent.getStringExtra("extraPort")`**
- 端口字符串（`Source.SIGNAL.strValueOf`，大小写/空格严格匹配）：
  `"Analog TV"`, `"Digital TV"`, `"VGA"`, `"Composite"`, `"YPBPR"`, `"HDMI 1"`, `"HDMI 2"`, `"HDMI 3"`
- 特殊值：`"HDMI"` → `handleHardKeyPort()`（模拟 HDMI 硬键：切回上次 HDMI / HDMI 1）；`"Super TV"` 同理（TV 硬键）；**不要用这两个来指定 HDMI1**
- `extraPort` 为空 → `getCurrentPortStringFromDb()`（上次信号源）；端口不在可用列表时回退到列表第一项
- `switchPort` → `SourceBase` handler msg 100 → `PortManager.doPortSwitch` → `SignalManager.switchPort` → MStar `TvManager.setInputSource`
- 另有一个给原桌面用的广播（`BaseActivity` 内动态注册，activity 存活才收）：
  `com.letv.desktop.action.switch_port` + extraPort

**直接命令**：
```
am start -n com.stv.signalsourcemanager/.MainActivity --es extraPort "HDMI 1"
```
（盒子接 HDMI2/3 就改字符串；需 root 或 shell 有权限启动该 Activity；本机 2345 root shell 可执行。）

## 2. 工厂/设置菜单

- `MTvSettingFactory.apk`（工厂菜单）：只有 **Power On Mode**（`getPowerOnMode/setPowerOnMode` → `setEnvironmentPowerMode`），**没有“开机信号源”**
- `MTvSettingUI.apk`：有 **HDMI CEC** 设置（`HDMI_CEC` 开关、Auto Standby、ARC、Device List）→ 电视端 CEC 支持
- 用户可修改的只有 `screen_off_timeout` 的屏保时间（见 06）

## 3. 开机自动进 HDMI 的可行方案

| 方案 | 做法 | 优缺点 |
|---|---|---|
| A. root 开机钩子 | 在 kdm hook 里（或派生等待脚本）等 `sys.boot_completed=1`，延时 8~15s（等 appdaemon/Aerial 启动完 + 盒子出图），执行上面的 `am start ... extraPort "HDMI 1"` | 本机 X3-43 已有 root，最稳；需要实机验证时序与“无信号”表现 |
| B. 开机自启 APK（无 root） | 写一个 `BOOT_COMPLETED` receiver 的小应用，延时 startActivity 到 `com.tv.hdmi1/.JumpActivity` 或直接 SignalSourceManager | 普通签名可装；风险：本机的“秒杀后台进程”与 appdaemon 拉桌面的时序需实测 |
| C. CEC | 盒子端开启 CEC（开机自动切换输入源），电视端开 HDMI_CEC | 零改动；取决于盒子是否支持 CEC（运营商盒子常不支持） |
| D. 预构建磁贴（见下） | 安装 `hdmi1/2/3.apk`，点一下切源（不是开机直达） | 0 风险、即装即用；仍需要人点一下 |

## 4. 参考仓库：jchliao/s50air-aerial

（克隆在本地 `ref/s50air-aerial`，仅阅读未执行脚本）

- 目标：乐视 S50 Air（Android 4.3 / API 18），“把老乐视改造成 Aerial 桌面”的面向 AI Agent 的可执行手册。
- 成果：
  1. 装 Aerial Lite 桌面（官方 `app.orchard.tv.lite`）
  2. 修 appdaemon 递归崩溃（平台签名改 appdaemon：Aerial 被系统标 `stopped=true` 时 appdaemon 启动桌面失败无限递归 → StackOverflowError）
  3. 魔改信号源管理器（去切换乐视桌面时的崩溃点，平台签名）
  4. 停用 36 个广告/上报/购物/儿童包（`scripts/01-debloat.sh`；注意 `com.stv.helper.service` 绝对不能停，只可停 `com.stv.helper.main`）
  5. **HDMI 直达磁贴**：`apk/hdmi1.apk`、`hdmi2.apk`、`hdmi3.apk`（各 3.4KB，MIT，自签）——`JumpActivity` 启动即 `startActivity(SignalSourceManager, extraPort="HDMI n")` 再 `finish()`；包名 `com.tv.hdmi1/2/3`
- 与我们的差异：
  - 他们的 appdaemon 崩溃痛点我们没踩：我们的 clone 包名是白名单里的 `com.letv.lekids`
  - `appdaemon-v3.apk`、`ssm-v3.apk`、`tvhelper.apk` **不在仓库里**：需要各电视自己的**平台签名密钥**（`docs/03` 的方法：root 下 `find / -name '*.pk8'`、老乐视部分固件在 `/system/etc/security/`）
  - `tvhelper`（uid1000 通道）也要平台签名；本机已有 root，不需要
  - 他们的 ADB 开启方法（S50 Air）：信号源页面按 `1 4 7`（同系列可试）
  - `docs/08-09` 还有 libskia.so 1 字节补丁修 VP8X 图标透明丢失，与本项目无关
- 可直接使用的成品：`apk/hdmi1/2/3.apk`（普通自签 App，系统安装器装即可）。但**只是桌面磁贴，不是开机自启**。

## 5. 状态

- 本机尚未实测 `am start ... extraPort` 与任何开机自启改动（离线分析完成）。
- 建议下一步（电视开机时）：直接 `am start -n com.stv.signalsourcemanager/.MainActivity --es extraPort "HDMI 1"` 验证切换；成功后写入开机钩子延时执行。
