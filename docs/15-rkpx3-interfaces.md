# rkpx3 车机接口使用说明（Android 4.4.4）

> 适用设备：`ro.product.device=rkpx3`，Android 4.4.4（KTU84Q），屏幕 1024x600、density 240。
> 本文档只说明各接口/数据的用法与字段，便于桌面应用接入。

---

## 1. 总体结构

车机系统内的业务数据分为四条通道，桌面应用可按需选择：

1. **车机服务（Binder）**：服务名 `car`，接口 `android.car.server.ICarService`（定义在 `/system/framework/framework.jar`）。提供 `request()`（读数据/发命令）与 `registerCallback()`（订阅事件/数据变化）。
2. **全局数据总线（DataManager）**：通过 `car` 的 `request(1, 100..107)` 读写；键分为 `state.*`、`canbus.*`、`media.*`、`radio.*`、`bt.*`、`video.state.*`、`tv.*`、`set.*` 等命名空间。
3. **系统广播**：`android.car.action.*`、`android.car.bt.*` 等，用于状态通知与控制命令。
4. **ContentProvider**：`content://carsetting/`（全局键值存取）、`content://carbt/`（蓝牙电话本/通话记录）、`content://com.android.ecar.provider.contacts/`。

底层数据流：

```
CAN 总线 / MCU(串口 ttyS0 38400) / 蓝牙模块
        │
        ├─ carService（"car" Binder）── state.* / engine / 音频 / 电台 / 视频 / 设备状态
        ├─ carCanbus 应用 ── 车型 CAN 解析、方向盘角度、室外温度、空调/雷达/TPMS 浮窗页面
        ├─ carMediaEx / carRadio / carBT / carAudioSetting ── 各业务界面与数据键
        └─ GOC 蓝牙服务（/dev/socket/goc_*）

对外统一由 ICarService.request / registerCallback、广播、ContentProvider 提供。
```

---

## 2. 核心服务 `car` 的接入

### 2.1 获取服务

```java
import android.car.server.ICarService;
import android.car.server.ICarCallback;
import android.os.ServiceManager;

ICarService car = ICarService.Stub.asInterface(
        ServiceManager.getService("car"));
```

- 编译时若使用标准 SDK，可把车机的 `/system/framework/framework.jar` 加入编译 classpath（其中包含 `android.car.server.ICarService`、`ICarCallback`、`android.car.define.*`、`android.car.media.MediaDefine` 等）；也可通过反射调用。
- `ICarService` 方法：

| 方法 | 说明 |
|---|---|
| `boolean registerCallback(Bundle info, ICarCallback cb)` | 注册回调；`info` 放 `cbk_set`、`key_filter`、`name` |
| `boolean unregisterCallback(ICarCallback cb)` | 注销回调（建议在 `onDestroy` 调用） |
| `int request(int type, int what, Bundle data)` | 请求/命令；返回值含义见各节，`data` 可能被写回结果 |
| `IBinder getService(String name, Bundle data)` | 取子服务；`name="bt"` 返回蓝牙 Messenger 的 Binder |

### 2.2 回调接口

```java
public class CarCallback extends ICarCallback.Stub {
    @Override
    public void onCarCallback(int type, int what, Bundle data) {
        // 回调运行在 Binder 线程，请自行切到主线程处理
    }
    @Override
    public int onCarGetClientData(int type, int what, Bundle data) {
        return 0;
    }
}
```

注册示例：

```java
Bundle info = new Bundle();
info.putInt("cbk_set", 1 | 4);          // 位掩码：1=Main, 4=BT
info.putStringArray("key_filter", new String[] {
        "state.", "media.", "bt.", "canbus."    // 前缀匹配；"*" 表示全部
});
info.putString("name", "MyDesktop");
car.registerCallback(info, callback);
```

`cbk_set` 位掩码（PRO_TYPE）：

| 位值 | 类型 | 内容 |
|---|---|---|
| 1 | Main | 数据变化、来源切换、进/退应用、MCU 按键、系统状态等 |
| 2 | Radio | 电台数据变化 |
| 4 | BT | 蓝牙状态、电话本 |
| 8 | Video | 视频/DVD/电视信号状态 |
| 16 | Setting | 设置（预留类型，主要用 Main 数据键） |
| 32 | McuRawCmd | MCU 原始命令（内部用） |
| 64 | CanBusCmd | CAN 原始数据帧 |
| 128 | UpdateCmd | 升级数据 |
| 256 | CanbusUpdateCmd | CAN 升级数据 |
| 512 | DspCmd | DSP（当前版本为空实现） |
| 1024 | TpmsCmd | TPMS 原始数据帧 |

`key_filter` 规则：字符串等于 `"*"` 匹配全部；否则按前缀匹配（如 `"media."` 匹配所有 `media.xxx`）。注册后可用 `request(1, 5, {key_filter:[...]})` 动态修改过滤。

### 2.3 Main 类型回调（type=1）的 `what`

| what | 含义 | `data` 字段 |
|---|---|---|
| 0 | 来源切换 | `app_to`(int)、`app_from`(int)、`reason`(String) |
| 1 | 数据变化 | `key`(String)、`value`(Object)、`_data_reason`(String) |
| 2 | MCU 请求转发 | `key`(String)、`arg_int`(int)、`bundle`(Bundle) |
| 3 | 进入应用 | `arg_int`(int，AppDefine 应用 ID) |
| 4 | 退出应用 | `arg_int`(int) |
| 5 | MCU 按键 | `arg_int`(int，McuKeyDefine 码值) |
| 6 | 系统状态变化 | `arg_int`=power 状态(0/1)、`arg_int1`=ACC 状态(0/1) |
| 7 | 客户端请求广播 | `key`(String)、`arg_int`(int)、`bundle`(Bundle) |
| 8 | MCU 已连接 | 无 |

`request(1, 103)` 写入数据、或状态变化时，所有注册且 `key_filter` 匹配的回调都会收到 `what=1` 的 `(key, value)`。`value` 类型由写入方决定：`Bundle.get("value")` 后按 `Integer/String/Long/Byte[]/Bundle` 等强转。

### 2.4 `request(type, what, Bundle)` 协议

通用 Bundle 键名：`arg_int`、`arg_int1`、`arg_int2`、`arg_int3`、`arg_string`、`arg_boolean`、`arg_float`、`arg_byte_array`、`arg_int_array`、`key`、`value`、`key_filter`(String[])、`bundle`(Bundle)、`app_id`、`reason`。

#### type=1（Main）

| what | 功能 | 入参 | 返回/回写 |
|---|---|---|---|
| 1 | 进入应用 | `app_id`、`reason` | 1 |
| 2 | 退出应用 | `app_id`、`reason` | 1 |
| 3 | 向 MCU 发按键码 | `arg_int`=McuKeyDefine 码值 | 1 |
| 4 | 取当前来源 ID | 无 | 返回 int（AppDefine 应用 ID） |
| 5 | 设置本客户端数据过滤 | `key_filter`(String[]) | 1/0 |
| 6 | 取主音量 | 无 | 返回 int（0..40） |
| 7 | 客户端请求 | `key`、`arg_int`、`bundle` | 见 2.7 |
| 8 | 发送车机按键事件 | `arg_int`=carKey(1..25)、`arg_int1`=action(0 按下/1 抬起) | 0 |
| 9 | 查询特殊应用状态 | `arg_int`=应用 ID | 1=进行中，0=否 |
| 10 | 查询 MCU 是否已连接 | 无 | 1/0 |
| 100 | 读单个数据键 | `key` | 1 并回写 `value`（不存在时 `value=null`） |
| 101 | 按前缀读数据 | `arg_string`=前缀 | 返回条数，`data` 被填为 键→值 |
| 102 | 按过滤器读数据 | `key_filter`(String[]) | 返回条数，`data` 被填为 键→值 |
| 103 | 写单个数据键 | `key`、`value` | 1/0 |
| 104 | 批量写数据键 | `bundle`（键→值） | 1/0 |
| 105 | 删除单个键 | `key` | 1 |
| 106 | 按前缀删除 | `arg_string` | 删除条数 |
| 107 | 按过滤器删除 | `key_filter` | 删除条数 |

读写数据键示例：

```java
// 读
Bundle q = new Bundle();
q.putString("key", "state.acc");
car.request(1, 100, q);
Object v = q.get("value");           // Integer

// 写（仅允许以 set. / canbus. / media. 开头的键）
Bundle w = new Bundle();
w.putString("key", "set.system.beep");
w.putInt("value", 1);
car.request(1, 103, w);
```

#### type=2（Radio）

| what | 功能 | 入参 | 返回/回写 |
|---|---|---|---|
| 1 | 读取电台数据 | 无 | 1，回写 `arg_byte_array`（RadioData 序列化字节，字段见 6.3） |
| 2 | 设置频率 | `arg_int`（高字节+低字节；如 FM 9870=0x268E） | 0 |
| 3 | 设置 PTY 索引 | `arg_int` | 0 |

#### type=4（BT）

| what | 功能 | 入参 | 返回/回写 |
|---|---|---|---|
| 1 | 读取蓝牙状态 | 无 | 1，回写 `arg_byte_array`（BtData 序列化，字段见 6.4） |
| 2 | 执行蓝牙功能 | `bt_fun`=BtFun 枚举序号、按功能附带 `arg_int`/`arg_string`/`name`/`number` | 0 |

`BtFun` 常用枚举序号见 6.4。

#### type=8（Video）

| what | 功能 | 入参 |
|---|---|---|
| 2 | 触摸视频层 | `type`、`point_x`、`point_y`（坐标按 800x480 换算） |
| 3 | 设置字幕编码 | `arg_int` |
| 4 | 选择目录 | `arg_int` |
| 5 | 选择文件 | `arg_int` |
| 6 | 设置播放类型 | `arg_int` |
| 7 | 选择 iPod 索引 | `arg_int` |
| 8 | 选择标题 | `arg_int` |
| 9 | 设置播放时间 | `arg_int`（0,时,分,秒 打包） |
| 10 | 退出电视搜台 | 无 |
| 11 | 通知电视有信号 | `arg_int`（1/0） |
| 12 | 数字键选曲 | `arg_int` |

#### type=64（CanBus）

| what | 功能 | 入参 |
|---|---|---|
| 1 | 发送 CAN 数据帧 | `arg_byte_array` |

收到 MCU/CAN 原始帧时回调：type=64、what=0、`data.getByteArray("arg_byte_array")`。

#### type=1024（TPMS）

| what | 功能 | 入参 |
|---|---|---|
| 1 | 发送 TPMS 原始数据 | `arg_byte_array` |

收到 TPMS 原始数据时回调：type=1024、what=0、`arg_byte_array`。

#### type=128 / 256（Update / CanbusUpdate）

| type | what | 功能 |
|---|---|---|
| 128 | 1 | 发送固件数据帧 `arg_byte_array`；回包回调 type=128 what=0 |
| 256 | 1 | 发送 CAN 升级数据帧 `arg_byte_array`；回包回调 type=256 what=0 |

#### type=512（Dsp）

当前版本 `DspWrapper.onDspRequest` 为空实现（返回 0），`getService("bt")` 之外无 DSP 子服务。音频均衡等参数通过 6.5 的 `set.audio.*` 数据键设置。

#### type=16（Setting）

请求处理表中没有独立 handler，设置项统一通过 type=1 写 `set.*` 数据键。

### 2.5 请求示例：常用操作

```java
// 取当前来源 ID
int source = car.request(1, 4, null);

// 进入内置应用（AppDefine.APP_ID_Setting=131074）
Bundle b = new Bundle();
b.putInt("app_id", 131074);
b.putString("reason", "desk");
car.request(1, 1, b);

// 查询倒车/前视是否进行中
Bundle s = new Bundle();
s.putInt("arg_int", 524298);          // APP_ID_BackCar
boolean inBackCar = car.request(1, 9, s) != 0;

// 调大主音量（发 MCU 音量键 5=VOLUME_UP，6=VOLUME_DOWN）
Bundle k = new Bundle();
k.putInt("arg_int", 5);
car.request(1, 3, k);
```

### 2.6 `getService("bt")`（蓝牙 Messenger）

```java
IBinder binder = car.getService("bt", null);
Messenger bt = new Messenger(binder);
```

发送 `Message` 的 `what`（BtDefine）：

| what | 含义 |
|---|---|
| 10 | 注册客户端（`msg.replyTo` 指向自己的 Messenger） |
| 11 | 注销客户端 |
| 100 | 查询全部状态 |
| 101 / 102 | 开始 / 停止搜索设备 |
| 103 | 获取配对设备 |
| 104 / 105 | 配对 / 删除配对 |
| 106 / 107 | 连接 / 断开 SPP |

客户端收到 `what=200`、`arg1=0`、`arg2=0`，`msg.obj` 为 Bundle，内容为键值对（如 `bt.remote_name`、`bt.remote_addr` 等，见 6.4）。

### 2.7 `request(1, 7, Bundle)` 的专用键

`data` 含 `key`(String)、`arg_int`(int)、`bundle`(Bundle)。以下 `key` 会被直接处理：

| key | 作用 |
|---|---|
| `set.system.wheel_info` | `arg_int` 高 16 位=键值、低 16 位=参数，转发到 MCU |
| `tv.exit_search` | 退出搜台 |
| `video.arm_request.exit_front_view` / `exit_back_view` | 退出前视 / 后视 |
| `video.arm_request.request_open_original_video` / `request_close_original_video` | 开关原始视频通道 |
| `video.arm_request.request_query_original_video_state` | 查询原始视频通道状态 |
| `video.arm_request.request_set_original_video_test` | 测试原始视频通道 |
| `set.factory.state` | `arg_int!=0` 通知进入工厂设置 |
| `state.calibration` | 校准状态 |
| `state.update` | 升级状态 |
| `set_request.audio.dsp_eq_value` | `arg_int` 高字节=索引、低字节=值；写 `set.audio.dsp_eq_value` 并发 MCU |
| `set_request.audio.sound_gain` | `arg_int` 高字节=通道、低字节=值；写 `set.audio.sound_gain` 并发 MCU |
| `main.request.ir_key` | 发送红外键值（转发 MCU） |
| `main.request.temp_mute` | 临时静音（转发 MCU） |
| 其它 key | 通过回调 type=1 what=7 转发给 `key_filter` 匹配 `key` 的客户端 |

---

## 3. 全局数据总线（DataManager）

### 3.1 命名空间与权限规则

- 键名规则：`前缀 + 名称`；按前缀过滤（`*` 为全部）。
- 写入限制：`request(1, 103/104)` 只接受以 `set.`、`canbus.`、`media.` 开头的键；其它键写入返回 0（`info.board_id` 等少数内部键除外）。
- 保存规则：`DataManager` 只对以 `#` 结尾的键自动写入 `carsetting` 数据库；不以 `#` 结尾的键为运行期值（重启后由服务重新生成或保持默认）。
- 写入时 `flags` 带“发 MCU”标志的 `set.*` 键会经 `McuSettingHelper` 翻译成 MCU 命令（见 6.5）。

### 3.2 常用数据键

**系统状态（`state.`，Main 回调可过滤 `state.`）**

| 键 | 类型 | 含义 |
|---|---|---|
| `state.vol` | int | 主音量 0..40 |
| `state.mute` | int | 静音 1/0 |
| `state.power` | int | 电源 1=开 0=关 |
| `state.acc` | int | ACC 1=开 0=关 |
| `state.brake` | int | 刹车状态 1=踩下 0=松开 |
| `state.gps_sound` | int | GPS 播报状态 |
| `state.calibration` | int | 校准状态 |
| `state.update` | int | 升级状态 |

**来源/通用（Main 回调 what=0 给出）**：当前来源 ID 与 AppDefine 对应，见 8.1；当前应用切换时同时有 what=3/4 的进入/退出通知。

**媒体（`media.`）**

| 键 | 类型 | 说明 |
|---|---|---|
| `media.is_playing` | int (0/1) | 内置播放器播放状态 |
| `media.id3` | Bundle | `file`、`title`、`artist`、`album`、`curr`(当前曲目序号)、`total`(曲目总数) |
| `media.index` | Bundle | `curr`、`total`、`file` |

> `media.time` 仅在 `MediaDefine` 中定义，当前播放器版本未写入该键；播放进度可通过内置播放器服务 Messenger 的 `MSG_REQ_DURATION_INFO` 查询（仅同应用内可用）。

**方向盘/室外温度（`canbus.`）**

| 键 | 类型 | 说明 |
|---|---|---|
| `canbus.has_steering_value` | int (0/1) | 是否有方向盘角度信号（首次收到后置 1） |
| `canbus.steering_value` | int | 当前方向盘角度原始值（与车型 `max_steering_value` 成比例，部分车型带偏移或取负，见 4.1） |
| `canbus.max_steering_value` | int | 满舵时对应的值（车型初始化时写入） |

**电话/蓝牙（`bt.`）**

| 键 | 类型 | 说明 |
|---|---|---|
| `bt.local_name` / `bt.local_addr` | String | 本机蓝牙名/地址 |
| `bt.remote_name` / `bt.remote_addr` | String | 当前连接设备名/地址 |
| `bt.pin` | String | 配对码 |
| `bt.call_name` / `bt.call_number` | String | 当前来电/去电姓名/号码 |
| `bt.talking_begin_millis` | long | 通话开始时间（uptimeMillis） |
| `bt.pb_current_count` | int | 电话本同步计数 |

**CAN 状态（`canbus.state.*` / `canbus.info.*`）**

协议中定义、可注册过滤的键：

| 键 | 类型 | 说明 |
|---|---|---|
| `canbus.state.air_data` | int/数组（由发布方决定） | 空调状态 |
| `canbus.state.door_data` | int | 车门状态 |
| `canbus.state.front_radar_data` | int | 前雷达 |
| `canbus.state.rear_radar_data` | int | 后雷达 |
| `canbus.state.left_radar_data` | int | 左雷达 |
| `canbus.state.right_radar_data` | int | 右雷达 |
| `canbus.request_to_can.*` | - | 发往 CAN 的请求键 |

> 说明：当前 GM 版 carCanbus 只向全局总线写入方向盘角度与室外温度；上述 `canbus.state.*` 键在本版本仅被 `CanbusManager` 作为订阅过滤器列出，未见写入方（车型 CAN 数据保留在 carCanbus 自身的界面状态中，见第 4 节）。

**视频/电视（`video.state.*`、`tv.*`）**

- `video.state.` 前缀：DVD/虚拟碟机播放信息，常用键如 `video.state.disc_type`、`video.state.file_count`、`video.state.curr_file`、`video.state.title_info`、`video.state.curr_play_time`、`video.state.curr_filename`、`video.state.dir_info.<n>`、`video.state.file_info.<n>` 等（详见 `VideoDefine`）。
- `tv.` 前缀：`tv.channel`、`tv.curr_freq`、`tv.freq_range`、`tv.search`、`tv.system`。

**设置（`set.`）**

- 音频：`set.audio.eq`、`set.audio.eq_bass`、`set.audio.eq_treb`、`set.audio.front_back`、`set.audio.left_right`、`set.audio.sound_channle`、`set.audio.dsp_eq_type`、`set.audio.dsp_eq_value`、`set.audio.sound_gain`、`set.audio.gps_mix_ratio`、`set.audio.dsp_delay_set#`
- 系统：`set.system.loud`、`set.system.beep`、`set.system.language`、`set.system.clock_show`、`set.system.pip`、`set.system.rds`、`set.system.backcar_*`、`set.system.gps_back_sound`、`set.system.gps_sound_mode`、`set.system.break_warning`、`set.system.vol_memory_enable`、`set.system.vol_memory_value`、`set.system.tv_enable`、`set.system.fm_tx_cfg`
- 工厂：`set.factory.canbus_type`、`set.factory.canbus_type_info`、`set.factory.radio_area`、`set.factory.radio_type`、`set.factory.radio_type_info`、`set.factory.rds_enable`、`set.factory.tv_type`、`set.factory.logo`、`set.factory.auto_power_on`、`set.factory.bt_mute`、`set.factory.coder_type`、`set.factory.power_amplifier`、`set.factory.has_right_view`、`set.factory.car_camera_type`、`set.factory.delay_backcar`、`set.factory.state`
- 视频/摄像头：`set.video.backcar_mirror`、`set.video.brightness`、`set.video.contrast`、`set.video.chroma`、`set.video.mode`
- 完整列表见 `SettingDefine`，上述键设置为持久值需使用 `#` 结尾的形式（如 `set.system.backcar_system#`、`set.system.frontview_system#`、`set.system.frontview_mirror#`、`set.system.gps_need_sd#`、`set..system.gps_app#`、`set.factory.canbus_type` 等，具体以 `SettingDefine` 常量为准）。

### 3.3 `content://carsetting/`（ContentProvider）

导出、无权限要求，适合读取持久化设置与诊断。

```java
ContentResolver cr = context.getContentResolver();
Uri uri = Uri.parse("content://carsetting/");

// 取全部键值
Bundle all = cr.call(uri, "GETALL", null, null);
// all 中键为带类型前缀的键（如 "#Bset.audio.eq"），值为字符串

// 取单个键
Bundle one = cr.call(uri, "GET", "bt.remote_addr", null);
String addr = (one != null) ? one.getString("bt.remote_addr") : null;

// 写入（只更新 provider 缓存/数据库，不触发实时业务；实时修改请用 CarService request）
cr.call(uri, "SET_" + key, "value", null);
cr.call(uri, "SETALL", null, bundle);
cr.call(uri, "DELALL", null, null);
```

### 3.4 `content://carbt/`（电话本/通话记录）

URIs：

- `content://carbt/phonebook/<BT地址>`、`.../phonebook/<BT地址>/<id>`、`.../phonebook/<BT地址>/count`
- `content://carbt/calllog/<BT地址>`、`.../calllog/<BT地址>/<id>`、`.../calllog/<BT地址>/count`

字段：`_id`、`_name`、`_number`、`_sort_key`、`_type`、`_begin_time`、`_during_time`。

`content://com.android.ecar.provider.contacts/phonebook` 支持按 `selectionArgs = {name, number}` 查询。

---

## 4. 车辆信息 / CAN / 摄像头

### 4.1 车型 CAN 与方向盘角度

- 当前车型 ID：`request(1, 100, {key:"set.factory.canbus_type"})`，值对应 `CanbusDefine.eCar_*`（如 94=GM_RZC、97=GM_XBS、81=GM_SP、136/137=GM_Cruze 等，完整映射也见 `/system/ziqi/canbus_name_cn.conf`）。
- CAN 版本字符串：`getprop car.canbus_version`（本机 `SGM_00_000_H1.00_211_V1.29.1608061`）。
- 方向盘角度（已发布到全局数据总线）：

```java
Bundle q = new Bundle(); q.putString("key", "canbus.steering_value");
car.request(1, 100, q);
Integer angle = (Integer) q.get("value");     // 原始值
// 满舵值读取 canbus.max_steering_value，用于换算比例/绘制角度
```

- 各车型初始化时写入 `canbus.max_steering_value`；`canbus.has_steering_value` 在首次收到有效角度后置 1。不同车型的 `steering_value` 可能取反或带偏移（例如 GM_RZC 为原始值/16、GM_XBS 为原始字节、Golf7 取负等），桌面若画方向盘建议用 `steering_value / max_steering_value` 做归一化。

### 4.2 室外温度广播

carCanbus 以 sticky 广播发布：

```java
IntentFilter f = new IntentFilter("android.car.action.OUT_TEMP");
// 广播 extras：out_temp(String，如 "26℃"/"79℉"/空串)、
//             text_color(int，可缺省)、text_size(int，可缺省)
```

立即读最近值可用 `registerReceiver(null, f)`。

### 4.3 CAN 原始数据通道

- 订阅原始 CAN 帧：注册回调 `cbk_set=64`，收到 `onCarCallback(64, 0, data)`，`data.getByteArray("arg_byte_array")` 为原始帧。
- 发送 CAN 数据帧：`request(64, 1, bundle)`，`bundle.putByteArray("arg_byte_array", frame)`。
- 原始帧由 MCU 串口协议封装，一般业务无需直接使用。

### 4.4 车速、车门、空调、雷达、胎压

- **车速**：当前版本 `car` 的全局数据键/广播中没有独立车速字段；车速在 carCanbus 内部各车型界面（`CarInfo`/`TripInfo`等）里由 CAN 帧直接解析显示。桌面应用可使用 GPS 速度（`Location.getSpeed()`，见第 7 节）或直接启动 carCanbus 的车型信息页面/浮窗。
- **车门/空调/雷达**：由 carCanbus 按车型解析后在自己的浮窗/页面显示；对外数据总线预留了 `canbus.state.air_data`、`canbus.state.door_data`、`canbus.state.front_radar_data`、`canbus.state.rear_radar_data`、`canbus.state.left_radar_data`、`canbus.state.right_radar_data` 键名（可订阅，当前 GM 版本未见写入）。
- **胎压（TPMS）**：
  1. 车型自带 TPMS：carCanbus 内部页面（如 `android.car.app.canbus.lanbao_tpms.CarTpmsActivity`、`fengtian_sp.TpmsInfo`、`jianghuairuifeng_s3_rzc.TpmsInfo` 等）直接解析 CAN 帧显示，无公开数据键；
  2. 外置 TPMS 通道：通过 `request(1024, 1, {arg_byte_array:[...]})` 向 MCU 发送 TPMS 命令，订阅回调 `cbk_set=1024`，`onCarCallback(1024, 0, data)` 的 `arg_byte_array` 为返回帧；MCU 命令子类型见 `McuDefine.TPMS_DATA=20`、`TPMS_DATA_TO_MCU=21`。

### 4.5 MCU 串口协议（了解即可）

- 串口：`/dev/ttyS0`（`/dev/ttyMcu`），默认 38400（`persist.car.mcu_baudrate`）。
- 帧格式（McuCmdParse）：

```
0xAA | LEN | COUNTER | FUN | SUB | DATA... | CHECKSUM | 0x55
```

- `LEN = 数据长度 + 2`（COUNTER..DATA 的字节数），`CHECKSUM = (LEN + COUNTER + FUN + SUB + DATA...) & 0xFF`。
- 常用 FUN（`McuDefine.CMD_MAIN_*`）：`CMD_MAIN_KEY=3`（按键）、`CMD_MAIN_CAR_STATE=6`、`CMD_MAIN_WHEEL=8`、`CMD_MAIN_CAR_STATE=6`、`CMD_MAIN_CANBUS=96`、`CMD_MAIN_RADIO=48`、`CMD_MAIN_VOL=2`、`CMD_MAIN_SET_AUDIO=73`、`CMD_MAIN_SET_SYS=75`、`CMD_MAIN_BACK_VIEW=55`、`CMD_MAIN_FRONT_VIEW=62`。
- 该串口由车机服务独占使用；桌面应用不要直接打开该设备，应通过第 2/3 节的请求/数据键/广播操作。

### 4.6 视频、倒车、前视摄像头（VehicleHelper）

系统库 `libvehicle_jni.so` 封装了 `/dev/vehicle`（`ioctl(int cmd, int[] args)`）与 `/dev/vehicle_t132`（`ezioctl(int cmd, int val)`）。JNI 类 `android.car.utils.VehicleHelper` 提供：

| 方法 | 对应 ioctl | 说明 |
|---|---|---|
| `enterCvbs()` / `enterCvbs(system)` | 0 | 打开 CVBS 视频通道（system 0=YUV 1=NTSC 2=PAL） |
| `exitCvbs()` | 1 | 关闭 CVBS |
| `enterDvd()` / `exitDvd()` | 2 / 3 | 打开/关闭 DVD 视频通道 |
| `getSignalType()` | 4 | 返回 0 无信号 / 1 NTSC / 2 PAL |
| `isSignalActive()` | 5 | 信号是否有效 |
| `getFastCarBackState()` | 6 | 快速倒车状态 |
| `enableFastCarBack(boolean)` | 7 | 开关快速倒车 |
| `enableVideoWin(boolean)` | 8 | 开关视频窗口 |
| `setBrightness(int)` / `getBrightness()` | 9 / 10 | 视频亮度 |
| `setContrast(int)` / `getContrast()` | 11 / 12 | 对比度 |
| `setSaturation(int)` / `getSaturation()` | 13 / 14 | 饱和度 |
| `setColorKey(int)` | 15 | 透明色键 |
| `setVideoMirror(boolean)` / `getVideoMirror()` | 16 / 17 | 画面镜像 |
| `setVideoInfo(x, y, w, h, rot)` | `IOCTL_VEHICLE_SET_INFO=2` | 视频窗口矩形与旋转（0=0°、1=180°、2=270°、3=90°、4=X 翻转、5=Y 翻转） |

T132 版本（方法名前缀 `t132`，命令码高 8 位固定 `0x100`）：`t132GetSignalType`、`t132IsSignalActive`、`t132GetFastCarBackState`、`t132SetBrightness`、`t132GetBrightness`、`t132SetContrast`、`t132GetContrast`、`t132SetSaturation`、`t132GetSaturation`。

倒车/前视是否正在显示：`request(1, 9, {arg_int: 524298(BackCar)/524299(BackView)/524300(FrontView)})` 返回 1/0；或订阅 Main 回调 what=3/4 的 `app_id`。

### 4.7 板卡 ID（CarJni）

`android.car.utils.CarJni`（`libcar_jni.so`，节点 `/dev/encrypt`）：

- `getBoardId()`：读取 32 字节板卡 ID（空字符结尾）并转字符串；
- `setBoardId(String)`：写入板卡 ID。
- 底层 `nativeCall(what, arg1, arg2, byte[] data, Object[] extra)`，`what=1` 读、`what=2` 写。

---

## 5. 按键 / 方向盘 / 触摸面板

### 5.1 触摸按键面板配置

路径 `/system/ziqi/touch_key/`，当前使用的面板由属性 `persist.car.touch_key` 指定（本机 `zcc_3361`）。文件格式示例（`zcc_3361`）：

```
#[ZCC-3361]
#Keys: POWER/HOME/BACK/VOLUMEDOWN/VOLUMEUP
#Size: 1024x669
CONFIG, LONG_AS_POWER_KEY, KEY_MUTE
TOUCH, false, false, false, true, 0, 1024, 0, 600, false, false
KEY, LEFT, 140, 666, 50, 50, KEY_MUTE
KEY, LEFT, 231, 666, 50, 50, KEY_HOME
KEY, LEFT, 324, 666, 50, 50, KEY_BACK
KEY, LEFT, 418, 666, 50, 50, KEY_VOLUMEDOWN
KEY, LEFT, 509, 666, 50, 50, KEY_VOLUMEUP
```

- `KEY, 位置, x, y, w, h, 短按KEY名[, 长按KEY名]`：按坐标区域映射到 Android 按键名（如 `KEY_HOME`、`KEY_BACK`、`KEY_VOLUMEUP`、`KEY_VOLUMEDOWN`、`KEY_MUTE`、`KEY_POWER`、`KEY_PLAY`、`KEY_NEXT`、`KEY_PREV`、`KEY_EQ`、`KEY_LOUD`、`KEY_NAVI`、`KEY_RADIO`、`KEY_AUDIO`、`KEY_SETUP`、`KEY_BT`、`KEY_BT_ANSWER`、`KEY_BT_HANGUP`、`KEY_DVD`、`KEY_TV`、`KEY_EJECT`、`KEY_FCAM`、`KEY_DIM` 等，完整映射见 `CarKeyImpl`）。
- `CONFIG, LONG_AS_POWER_KEY, KEY_MUTE`：长按指定键映射为 `KEY_POWER` 功能。
- 触摸屏事件由 `/dev/input/event0`（goodix-ts）读取，物理按键设备为 `/dev/input/event1`（s3c-button）。

### 5.2 车机按键（CarKey）定义

`CarKeyDefine`（`arg_int` 码值）：

| 码值 | 含义 | 码值 | 含义 |
|---|---|---|---|
| 1 | POWER | 13 | PLAY |
| 2 | HOME | 14 | NEXT |
| 3 | BACK | 15 | PREV |
| 4 | MENU | 16 | EQ |
| 5 | VOLUME_UP | 17 | LOUD |
| 6 | VOLUME_DOWN | 18 | DVD |
| 7 | MUTE | 19 | TV |
| 8 | MODE/SRC | 20 | BT |
| 9 | GPS/NAVI | 21 | BT_ANSWER |
| 10 | RADIO/BAND | 22 | BT_HANGUP |
| 11 | AUDIO | 23 | EJECT |
| 12 | SETUP | 24 | FCAM |
| | | 25 | DIM |

Android 按键码 → CarKey 映射（`CarKeyImpl.sKeyCodeToCarKey`）：

| Android KeyCode | CarKey | Android KeyCode | CarKey |
|---|---|---|---|
| 26(POWER) / 27(CAMERA) | 1 | 131(VOLUME_UP) | 7 |
| 24(VOLUME_UP) | 5 | 132(VOLUME_DOWN) | 8 |
| 25(VOLUME_DOWN) | 6 | 133(SEARCH) | 9 |
| 135(PLAY) | 13 | 134(耳机按键) | 10 |
| 136(MEDIA_NEXT) | 14 | 138(STOP) | 16 |
| 137(MEDIA_PREVIOUS) | 15 | 139(FORWARD) | 17 |
| 140(PIP) | 20 | 141(REWIND) | 11 |
| 142(MENU) | 12 | 188(BUTTON_1) | 21 |
| 189(BUTTON_2) | 22 | 190(BUTTON_3) | 18 |
| 191(BUTTON_4) | 19 | 192(BUTTON_5) | 23 |
| 193(BUTTON_6) | 24 | 194(BUTTON_7) | 25 |

### 5.3 方向盘/MCU 按键的传递

- 车机服务的 `CarInputController` 在窗口管理链路中先处理按键：
  - `CarKeyImpl.keycodeToCarKey()` 把音量/电源/媒体等按键转换为 CarKey；
  - 音量键(5/6)、静音(7)、模式(8)、GPS(9)、收音机(10)、音频设置(11)、设置(12)、播放(13)、下一曲(14)、上一曲(15)、EQ(16)、LOUD(17)、DVD(18)、TV(19)、BT(20)、弹出(23)、前视(24)、亮度(25) 等交由车机逻辑处理/发送 MCU 命令；
  - 媒体播放键在相应来源下会通过 `InputManager.injectInputEvent` 发送标准 KeyEvent：85=MEDIA_PLAY_PAUSE、86=MEDIA_STOP、87=MEDIA_NEXT、88=MEDIA_PREVIOUS（桌面可直接重写 `onKeyDown` 接收）；
  - HOME 键(KEYCODE_HOME=3) 和 MENU/BACK 等标准按键会正常派发给当前应用。
- MCU 上报的按键（`McuCallbackImpl.onMcuKey`）常用码值：

| 码值 | 含义 | 处理 |
|---|---|---|
| 12 | 音频设置键 | 进入/退出 AudioSetting |
| 47 | GPS/导航键 | 进入/退出导航应用 |
| 88 / 164 | 设置键 | 进入/退出设置 |
| 108 | 返回 | 转为 KEYCODE_BACK(4) |
| 143 / 144 | POWER_ON / POWER_OFF | 电源状态 |
| 155 | 主菜单键 | 转为 KEYCODE_HOME(3)（或展开状态栏） |
| 170 | 语音键 | 发送 `android.car.action.VOICE_BUTTON` |
| 50 | 提示音（beep） | 发 MCU 提示音 |
| 64 / 65 / 66 / 67 | 播放暂停 / 停止 / 上一曲 / 下一曲 | 转发到当前媒体/蓝牙/车机来源 |
| 59 / 60 / 62 / 63 | 挂断 / 接听 / 接听挂断切换 / 音频通道切换 | 电话控制 |
| 131 / 132 | 下一频道 / 上一频道 | 电台 |

- 回调订阅 MCU 按键：`cbk_set=1`，`onCarCallback(1, 5, data)`，`data.getInt("arg_int")` 为按键码值（同时 `onClientRequest`/广播也可触发车机行为）。
- 桌面发送按键给车机：`request(1, 3, {arg_int: mcuKey})` 发 MCU 键；`request(1, 8, {arg_int: carKey, arg_int1: action})` 发车机 CarKey 事件。
- 广播方式发送控制命令（发送到车机服务接收器，无返回）：

| action | extras | 作用 |
|---|---|---|
| `android.car.action.CAR_KEY` | `arg_int`=carKey、`action`(0/1)、`repeatCount`(int) | 模拟车机按键 |
| `android.car.action.MCU_KEY` | `arg_int`=MCU 键码 | 发 MCU 按键 |
| `android.car.action.POWER_KEY` | - | 发电源键(32) |
| `android.car.action.BEEP` | - | 提示音 |
| `android.car.action.BT_PICKUP` / `BT_HANGUP` | - | 接听/挂断电话 |
| `android.car.action.SHOW_AUDIO_PANEL` | - | 显示音量面板 |
| `android.car.action.TOGGLE_MUTE` | - | 切换静音 |
| `android.car.action.SET_MUTE` | `arg_boolean`、`show_ui`(boolean) | 设置静音 |
| `android.car.action.TURN_OFF_SCREEN` | - | 关闭屏幕 |
| `android.car.action.SET_SYSTEM_PROP` | `key`、`value`(String) | 设置系统属性 |
| `android.car.action.TAKE_SCREENSHOT` | - | 截屏 |
| `android.car.action.ENTER_EMPTY_SOURCE` | - | 进入空源 |
| `android.car.action.TEMP_SET_HEART_BEAT` | `arg_int`(0/1) | 心跳开关 |
| `android.car.action.TEST_CMD` | `arg_string` | 测试命令 |

- 注意：车机服务自身在按键链路中会优先拦截音量/电源/来源等按键；桌面若要接管媒体键，需要让当前页面获得焦点并处理标准 KeyEvent，或通过 `android.car.action.CAR_KEY`/`request(1, 8)` 主动触发车机行为。

---

## 6. 音频 / 媒体 / 收音机 / 蓝牙 / 语音

### 6.1 内置媒体播放器（android.car.app.media）

**控制命令（广播）**

| action | extras | 说明 |
|---|---|---|
| `android.car.action.MEDIA_CMD` | `cmd`(String)：`play` / `pause` / `play_pause` / `stop` / `next` / `prev` | 控制内置播放器 |
| `android.car.action.MEDIA_BUTTON` | `button`(int)：1=播放暂停 2=播放 3=暂停 4=停止 5=下一曲 6=上一曲（`MediaDefine.BUTTON_*`） | 同上 |
| `android.intent.action.MEDIA_BUTTON` | `android.intent.extra.KEY_EVENT`(KeyEvent) | 标准媒体键（85/86/87/88/126/127） |
| `android.car.action.app.START_APP_MEDIA` | - | 打开内置媒体应用 |

**状态数据键（订阅 `cbk_set=1`、`key_filter=["media."]`）**

- `media.is_playing`：int，1=播放中，0=停止/暂停
- `media.id3`：Bundle，含 `file`、`title`、`artist`、`album`、`curr`（当前项）、`total`（总数）
- `media.index`：Bundle，含 `curr`、`total`、`file`

```java
@Override
protected void onDataChange(String key, Object value) {
    if ("media.id3".equals(key)) {
        Bundle id3 = (Bundle) value;
        String title = id3.getString("title");
        String artist = id3.getString("artist");
    } else if ("media.is_playing".equals(key)) {
        boolean playing = ((Integer) value) != 0;
    }
}
```

**内置播放器服务 Messenger 协议（同应用内使用，`PlayerDefine`）**

- 消息：`MSG_REQ_MEMORY_PLAY(10)`、`MSG_REQ_PLAYLIST(11)`、`MSG_SET_PLAYLIST(12)`、`MSG_SET_PLAYLIST_POS(13)`、`MSG_PLAY(20)`、`MSG_PAUSE(21)`、`MSG_STOP(22)`、`MSG_PREV(23)`、`MSG_NEXT(24)`、`MSG_SEEK(25)`、`MSG_SWITCH_PLAY(26)`、`MSG_REQ_PLAYING_INFO(30)`、`MSG_REQ_DURATION_INFO(31)`、`MSG_REQ_META_INFO(32)`、`MSG_REQ_PLAY_MODE(33)`、`MSG_PREPARED(34)`、`MSG_SET_PLAY_MODE(40)`、`MSG_SWITCH_PLAY_MODE(41)`、`MSG_SWITCH_SHUFFLE(42)`、`MSG_SWITCH_REPEAT(43)`。
- 播放类型：`PLAY_TYPE_AUDIO=0`、`PLAY_TYPE_VIDEO=1`、`PLAY_TYPE_AUTO=-1`。
- 播放模式：`PLAY_MODE_REPEAT_ONE=1`、`REPEAT_ALL=2`、`REPEAT_DIR=3`、`SHUFFLE_ALL=4`、`SHUFFLE_DIR=5`。

### 6.2 音量与静音

- 读主音量：`car.request(1, 6, null)`，返回 0..40（MCU 主音量）。
- 数据键：`state.vol`(int)、`state.mute`(int)。
- 广播：`android.car.action.SHOW_AUDIO_PANEL`、`TOGGLE_MUTE`、`SET_MUTE`（`arg_boolean`、`show_ui`）。
- 按键：CarKey 5=音量+、6=音量-、7=静音；对应 `request(1, 3, {arg_int: 5/6})`。

### 6.3 收音机（carRadio）

**请求**

```java
// 读取电台数据（RadioData，字节序见字段表）
Bundle r = new Bundle();
car.request(2, 1, r);
byte[] radioBytes = r.getByteArray("arg_byte_array");
RadioDefine.RadioData data = new RadioDefine.RadioData();
data.readFromByteArray(radioBytes, 0, radioBytes.length);

// 设置频率（高字节、低字节）：FM 98.7MHz -> 9870 = 0x268E -> arg_int=0x268E
Bundle f = new Bundle(); f.putInt("arg_int", 0x268E);
car.request(2, 2, f);

// 设置 PTY 索引
Bundle p = new Bundle(); p.putInt("arg_int", 1);
car.request(2, 3, p);
```

`RadioData` 字段（`readFromByteArray` 顺序）：

`nBandType`、`nCurPos`、`nMainFreq`、`nSeekState`、`nFlag`、`nSubFreq1`..`nSubFreq6`、`nFreqStep`、`nFreqMin`、`nFreqMax`、`nFlagRds`、`strRdsPs`(String)、`nPtyRecvIndex`、`nPtySelIndex`。

- 波段：`BAND_FM1/FM2/FM3=0/1/2`、`BAND_OIRT=3`、`BAND_AM1/AM2/AM3=4/5/6`、`BAND_LW1/LW2=7/8`、`BAND_WB=9`、`BAND_SW1..SW9=10..18`。
- 搜台状态：`SEEK_IDLE=0`、`SEEK_AUTO=1`、`SEEK_AF=2`、`SEEK_TA=3`、`SEEK_PTY=4`、`SEEK_PI=5`、`SEEK_AMS=6`、`SEEK_PS=7`、`SEEK_PS_STOP_5S=8`、`SEEK_SCAN=9`、`SEEK_SCAN_STOP_5S=10`。
- 回调（`cbk_set=2`，type=2）：what=65537（基础信息，byte[]，格式同 RadioData）、65538（频率信息）、65539（频率范围）、4（RDS 标志）、5（RDS 文本）、6（PTY 接收索引）、7（PTY 选择索引）。
- 语音/广播控制：`android.car.action.RADIO_CMD`（`_cmd`=`next`/`prev`，或 `_band`=`FM`/`AM`、`_freq`=频率字符串；`VoiceCmdDefine`）。

### 6.4 蓝牙 / 电话 / 蓝牙音乐（carBT + GOC）

**车机服务接口**

- 注册回调：`cbk_set=4`（type=4）。
- 回调 what（type=4）：

| what | 含义 | `data` |
|---|---|---|
| 65537 | 电源状态 | `curr_state`、`last_state`（BtPowerState 序号） |
| 65538 | HFP 状态 | `curr_state`、`last_state`（BtHfpState 序号） |
| 65539 | A2DP 状态 | `curr_state`、`last_state`（BtA2dpState 序号） |
| 65544 | 电话本同步状态 | `curr_state`、`last_state`（BtPhonebookState 序号） |
| 65540 | 语音状态 | `curr_state`、`last_state`（BtVoiceState 序号） |
| 9 | 电话本条目 | `count`、`name`、`number` |

- 读状态：`request(4, 1, bundle)`，返回 `arg_byte_array` 为 BtData 序列化字节（字段顺序：powerState、lastPowerState、hfpState、lastHfpState、a2dpState、lastA2dpState，均为枚举 ordinal 的 int）。
- 控制：`request(4, 2, bundle)`，`bt_fun`=BtFun ordinal，`arg_int` 视功能而定，`name`/`number`/`arg_string` 视功能而定。

`BtFun` 常用序号（顺序见 `BtDefine.BtFun`）：

| 序号 | 功能 | 序号 | 功能 |
|---|---|---|---|
| 1 | 连接 | 13 | A2DP 播放/暂停 |
| 2 | 断开 | 14 | A2DP 停止 |
| 3 | 复位 | 15 | A2DP 下一曲 |
| 4 | 接听 | 16 | A2DP 上一曲 |
| 5 | 拒接 | 17 | 电话本同步开始 |
| 6 | 挂断 | 18 | 电话本同步停止 |
| 7 | 拒接或挂断 | 19 | 查询 HFP 状态 |
| 8 | 拨号（`number`、`name`） | 20 | 读取本机名称 |
| 9 | DTMF（`arg_int`=BtDTMF） | 21 | 设置本机名称（`arg_string`） |
| 10 | 音频通道切换 | 22 | 读取 PIN |
| 11 | 音频切到手机 | 23 | 设置 PIN（`arg_string`） |
| 12 | 音频切到蓝牙 | 24 | 重拨 |

- 广播（sticky）：
  - `android.car.action.BT_HFP_STATE_CHANGED`、`android.car.action.BT_A2DP_STATE_CHANGED`：`curr_state`、`last_state`（枚举 ordinal）
  - `android.car.action.BT_POWER_STATE_CHANGED`、`android.car.action.BT_PB_STATE_CHANGED`
  - `android.car.bt.CONNECTED`、`DISCONNECTED`、`ENTER_TEL`、`EXIT_TEL`
  - `android.car.action.BT_TYPE_CHANGED`、`android.car.action.SHOW_BT_NEED_CONNECT_DLG`
- 数据键：`bt.local_name`、`bt.local_addr`、`bt.remote_name`、`bt.remote_addr`、`bt.pin`、`bt.call_name`、`bt.call_number`、`bt.talking_begin_millis`、`bt.pb_current_count`（`cbk_set=1` 且 filter 含 `bt.` 时收到变化通知）。
- 扩展 Messenger：`getService("bt")`（见 2.6）。
- 电话本/通话记录：ContentProvider `content://carbt/`（见 3.4）。

**底层 GOC 蓝牙通道（系统内部实现，了解即可）**

- 本地 socket（路径位于 `/dev/socket/`）：
  - `goc_control`（文本控制通道，播放器发 `AT#VB\r\n` / `AT#VA\r\n` / `AT#MC\r\n` 等）
  - `goc_data`（蓝牙音频 PCM 数据通道）
  - `goc_serial`（AT 指令/事件通道）
  - `goc_spp`（SPP 通道）
- 指令格式：`AT#` + 两字符命令 + 参数 + `\r\n`；事件以 `\r\n` 开头。常用命令：`AT#CE` 接听、`AT#CW` 拨号、`AT#CG` 结束通话、`AT#CX` DTMF、`AT#MI` 重连 A2DP、`AT#MK` 获取音乐信息、`AT#ML` 查询 AVRCP 状态、`AT#SP` SPP 连接等（完整表见 `Commands` 常量）。
- 事件示例：`IB`/`IA` HFP 连接/断开、`MU`/`MY` A2DP 连接/断开、`ID` 来电、`IC` 通话成功、`IF` 挂断、`IS` 初始化完成等。
- 系统应用 `com.goodocom.gocsdk` 提供 `IGocsdkService`（电话、电话本、音乐、配对搜索、HID/SPP）与 `IGocsdkCallback` 回调；同应用内使用。桌面应用优先使用 CarService 的 `request(4,...)`/`cbk_set=4`/广播，不建议直接操作这些 socket。

### 6.5 音效/均衡器（carAudioSetting 与 `set.audio.*`）

- 写入键（`request(1, 103)`，key/value 为 int，除非注明）：
  - `set.audio.eq`（EQ 模式 1..6：1=NORMAL、2=JAZZ、3=CLASSIC、4=ROCK、5=POP、6=FLAT）
  - `set.audio.eq_bass`、`set.audio.eq_treb`（0..20）
  - `set.audio.front_back`、`set.audio.left_right`（左右/前后平衡）
  - `set.audio.loud`→ `set.system.loud`（响度开关）
  - `set.audio.dsp_eq_type`、`set.audio.dsp_eq_value`（byte[]）、`set.audio.sound_gain`（byte[]）
  - `set.audio.gps_mix_ratio`、`set.audio.sound_channle`
- 广播：`android.car.action.EQ_SETTING_CHANGED`（extra `set.audio.eq`）、`android.car.action.LOUD_SETTING_CHANGED`（extra `set.system.loud`）。
- `McuSettingHelper` 会把这些键翻译为 MCU 命令（`set.audio.eq`、`eq_bass`、`eq_treb`、`front_back`、`left_right`、`sound_channle`、`dsp_eq_type`、`gps_mix_ratio`、`set.system.loud`、`beep` 等）。

### 6.6 语音相关广播

- `android.car.action.VOICE_BUTTON`：按下语音键（MCU key 170）时发出。
- `VoiceCmdDefine`：
  - `android.car.action.MEDIA_CMD`（`_cmd`：`next`/`prev`/`volume_add`/`volume_sub`）
  - `android.car.action.RADIO_CMD`（`_cmd`/`_band`/`_freq`）
  - `android.car.action.BT_CMD`（`_cmd`/`_type`）
  - `android.car.action.SYSTEME_CMD`（`_cmd`/`_type`）

---

## 7. GPS 定位

- 系统 HAL：`/system/lib/hw/gps.default.so`，配置文件 `/system/etc/zsgps.conf`：
  - `ComDeviceName = /dev/ttyS3`（`/dev/ttyGps`），`ComBaudRate = 921600`；
  - `gps.conf` 配置了 NTP 与 AGPS 服务器。
- 属性：`ro.factory.hasGPS=true`。
- 应用层直接用 Android 标准定位接口：

```java
LocationManager lm = (LocationManager) getSystemService(Context.LOCATION_SERVICE);
Location loc = lm.getLastKnownLocation(LocationManager.GPS_PROVIDER);
if (loc != null) {
    double speed = loc.getSpeed();       // m/s，GPS 速度
    double lat = loc.getLatitude();
    double lon = loc.getLongitude();
}
lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000, 0, locationListener);
lm.addGpsStatusListener(gpsStatusListener);   // 卫星状态
lm.addNmeaListener(nmeaListener);             // 原始 NMEA 语句
```

- 需要 `android.permission.ACCESS_FINE_LOCATION`。
- 车机服务启动完成后会自动用 `LocationManager` 监听 GPS 时间（`GpsTimeAutoUpdate`），并按其结果同步系统时间（由 `auto_time` 设置控制）。
- 车机导航键（MCU key 47）进入/退出导航应用；当前选择的导航应用保存在 `set..system.gps_app#`（值 `包名/Activity名`），是否等待地图卡由 `set.system.gps_need_sd#` 控制（1/0）；GPS 应用 ID 为 `262144`（`APP_ID_GPS`）。
- `carGpsLoader` 的 `GpsSelector` 只允许声明了 `ACCESS_FINE_LOCATION` 的普通应用作为导航应用；黑名单文件 `/system/ziqi/gps_black_list.conf`。

---

## 8. 系统应用、来源与广播

### 8.1 应用 ID（AppDefine）与来源

`request(1, 4)` 返回当前来源 ID；`request(1, 1/2)` 进入/退出应用时传 `app_id`。常用 ID：

| 类型 | ID | 名称 |
|---|---|---|
| 来源 | 65536 | Radio |
| 来源 | 65537 | BT |
| 来源 | 65539 | EmptySource |
| 来源 | 65546 | DVD |
| 来源 | 65547 | USB |
| 来源 | 65548 | SD |
| 来源 | 65549 | AUX |
| 来源 | 65550 | TV |
| 来源 | 65551 | DVBT |
| 来源 | 65552 | CMMB |
| 来源 | 65553 | IPOD |
| 来源 | 65554 | CDC |
| 来源 | 65555 | VirtualDisc（内置媒体/碟机） |
| 来源 | 65556 | CarUsb |
| 来源 | 65557 | MP4（内置媒体） |
| 来源 | 65558 | CarOriginal |
| 来源 | 65559 | OnStar |
| 普通 | 131072 | Home |
| 普通 | 131074 | Setting |
| 普通 | 131075 | AudioSetting |
| 普通 | 131076 | Update |
| GPS | 262144 | GPS（导航） |
| GPS | 262145 | GpsLoader |
| 特殊 | 524298 | BackCar（倒车） |
| 特殊 | 524299 | BackView（后视） |
| 特殊 | 524300 | FrontView（前视） |
| 特殊 | 524301 | BtTalking（蓝牙通话） |

类型掩码：`APP_TYPE_SOURCE=0x10000`、`APP_TYPE_NORMAL=0x20000`、`APP_TYPE_GPS=0x40000`、`APP_TYPE_SPECIAL=0x80000`。

### 8.2 系统应用入口（按 category 查询或 action 启动）

系统车机应用大多声明了 `android.car.category.CAR_APP`（普通车机应用）或 `android.car.category.CAR_SOURCE`（来源类应用），可用于筛选：

```java
Intent i = new Intent(Intent.ACTION_MAIN);
i.addCategory("android.car.category.CAR_APP");
List<ResolveInfo> apps = getPackageManager().queryIntentActivities(i, 0);
```

常用入口：

| 功能 | action / 组件 |
|---|---|
| 收音机 | `android.car.app.radio/.RadioMain`（LAUNCHER/CAR_APP） |
| 内置媒体 | `android.car.app.media/.MediaMain`（LAUNCHER/CAR_APP）；`android.car.action.app.START_APP_MEDIA` |
| 蓝牙电话 | `android.car.app.bt/.BtMain`（LAUNCHER/CAR_APP） |
| 音频设置 | action `android.car.settings.AUDIO_SETTINGS`（`android.car.app.audio_setting/.AudioSetting`） |
| 系统设置 | 包名 `com.android.settings`（`carSettings`） |
| GPS/导航选择 | `android.car.app.gps/.GpsMain`、`GpsSelector` |
| 工厂设置 | action `android.car.action.FACTORY_SETTING`（`android.car.app.factorysetting/.FactoryActivity`） |
| 系统/安卓/MCU 升级 | action `android.car.settings.SYSTEM_UPDATE_SETTINGS`、`android.car.action.app.ANDROID_UPDATE`、`android.car.action.app.MCU_UPDATE` |
| 硬件检测/工程页 | action `android.car.action.app.BOARD_CHECK`（`android.car.app.boardcheck/.BoardCheckActivity`，含 GPS/NMEA/UART/I2C/屏幕/触摸/属性设置等子页） |
| 应用助手 | action `android.car.action.app.APP_ASSISTANT`（`android.car.app.apk/.FragmentMainActivity`） |
| CAN 设置/升级 | action `android.car.action.CANBUS_UPDATER`；各车型页面在 `android.car.app.canbus.*`；主入口 `android.car.app.canbus/.MainActivity` |
| 视频/摄像头模式 | `android.car.app.video/.ModeDvd`、`ModeUsb`、`ModeSd`、`ModeIPod`、`ModeAux`、`ModeTv`、`ModeCmmb`、`ModeCdc`、`ModeFrontView`；倒车 `ModeBackCar`、后视 `ModeBackView` |
| 悬浮球 | `android.car.app.floatball/.MainActivity`，服务 `FloatBallService` |
| 语音服务 | `android.car.server.voice` |
| 行车记录仪 | `android.car.app.dvr` |

默认应用列表配置：`/system/ziqi/app_setting_list.conf`（允许出现在设置/应用列表的车机应用）；`/system/ziqi/def_app_disable.conf`（默认禁用：`android.car.app.video/.ModeIPod`、`ModeTv`、`ModeCmmb`、`ModeDvd`）。

### 8.3 系统广播汇总

| action | 类型 | extras/说明 |
|---|---|---|
| `android.car.action.ACC_STATE` | sticky | `arg_int`=ACC 状态 0/1 |
| `android.car.action.CAR_MODE` | sticky | 模式信息（`CarModeInfo`） |
| `android.car.action.CAR_SERVICE_STARTED` | 普通 | 车机服务启动完成 |
| `android.car.action.SYSTEM_FIRST_BOOTED` | 普通 | 首次开机完成 |
| `android.car.action.OUT_TEMP` | sticky | `out_temp`、`text_color`、`text_size` |
| `android.car.action.MEDIA_BUTTON` | 普通 | `button`（1..6） |
| `android.car.action.VOICE_BUTTON` | 普通 | 无 |
| `android.car.action.START_ACTIVITY` | 普通 | `shortcut`（如 `"youtube"`） |
| `android.car.action.EQ_SETTING_CHANGED` | 普通 | `set.audio.eq`(int) |
| `android.car.action.LOUD_SETTING_CHANGED` | 普通 | `set.system.loud`(int) |
| `android.car.action.BT_HFP_STATE_CHANGED` | sticky | `curr_state`、`last_state` |
| `android.car.action.BT_A2DP_STATE_CHANGED` | sticky | `curr_state`、`last_state` |
| `android.car.action.BT_POWER_STATE_CHANGED` | 普通 | `curr_state`、`last_state` |
| `android.car.action.BT_PB_STATE_CHANGED` | 普通 | `curr_state`、`last_state` |
| `android.car.bt.CONNECTED` / `DISCONNECTED` / `ENTER_TEL` / `EXIT_TEL` | 普通 | 无 |
| `android.car.action.BT_TYPE_CHANGED` | 普通 | 无 |
| `android.car.action.CANBUS_CONFIG_CHANGED`、`CANBUS_ID_CHANGED` | 普通 | CAN 配置/车型 ID 变化 |
| `android.car.action.SHOW_BT_NEED_CONNECT_DLG` | 普通 | 提示连接蓝牙 |
| `android.car.action.DEVICE_NOT_EXIST` | 普通 | 来源设备不存在 |
| `android.car.action.NOT_ALLOW_START_APP` | 普通 | 应用不允许启动提示 |
| `android.car.action.ONE_KEY_CLEAN` | 普通 | 一键清理 |
| `android.car.action.REQUEST_REBOOT` | 普通 | 请求重启 |
| `android.car.action.SLIDING_SCREEN_INFO` | 普通 | `state.sliding_screen_info`(int)/`state.sliding_screen_test_info`(int) |
| `android.car.action.IDRIVER_INFO` | 普通 | 驾驶辅助信息 |
| `android.car.action.WAITING_FOR_GPS_CARD` | 普通 | 等待地图卡提示 |
| `android.car.action.GESTURE_SWIPE_FROM_BOTTOM/LEFT/RIGHT` | 普通 | 手势事件 |

---

## 9. 系统属性与设备节点

### 9.1 常用属性（只读查询 `SystemProperties.get`/`getprop`）

| 属性 | 本机值/说明 |
|---|---|
| `ro.product.device` | `rkpx3` |
| `ro.build.version.release` | `4.4.4` |
| `ro.factory.hasGPS` | `true` |
| `ro.kernel.android.gps` | `ttyS0` |
| `car.canbus_version` | `SGM_00_000_H1.00_211_V1.29.1608061` |
| `car.mcu_version` | `AUG 15 2016 685X TPab` |
| `ro.car.chipid` | 板卡芯片 ID |
| `ro.carrier` | `unknown` |
| `persist.car.mcu_uart` | `/dev/ttyS0` |
| `persist.car.mcu_baudrate` | `38400` |
| `persist.car.bt_uart` | `/dev/ttyS1` |
| `persist.car.bt_type` | `1`（BC6） |
| `persist.car.touch_key` | `zcc_3361` |
| `persist.car.canbus_type`（数据键为 `set.factory.canbus_type`） | 车型 ID |
| `persist.car.status_bar_by_home`、`status_bar_gesture`、`status_bar_vol`、`status_bar_*` | 状态栏显示策略 |
| `persist.car.lcd_bri`、`lcd_con`、`headlight_dim`、`night_mode_level` | 屏幕亮度/背光参数 |
| `persist.car.power_off_delay`、`power_off_mode` | 关机延时/模式 |

### 9.2 设备节点

| 节点 | 权限 | 说明 |
|---|---|---|
| `/dev/vehicle` | 0666 misc | 视频/摄像头控制（`VehicleHelper.ioctl`） |
| `/dev/vehicle_t132` | 0666 misc | T132 视频通道控制（`ezioctl` 高字节 0x100） |
| `/dev/encrypt` | 0666 misc | 板卡 ID 加密读写（`CarJni`） |
| `/dev/ttyS0`（`ttyMcu`） | 0666 | MCU 串口（车机服务使用） |
| `/dev/ttyS1`（`ttyBt`） | 0666 | 蓝牙串口（GOC 服务使用） |
| `/dev/ttyS3`（`ttyGps`） | 0666 | GPS 模块串口（定位服务使用，921600） |
| `/dev/socket/goc_control` | 0666 | GOC 控制通道 |
| `/dev/socket/goc_data` | 0666 | GOC 音频 PCM 通道 |
| `/dev/socket/goc_serial` | 0666 | GOC AT 指令通道 |
| `/dev/socket/goc_spp` | 0666 | GOC SPP 通道 |
| `/dev/socket/car_socket_server`（抽象名 `@car_socket_server`） | - | 车机内部 socket：`enter_cali`、`touch_report_*`、`audio_add`/`audio_remove`、`utc_date_time`、`apply_factory_setting`、`system_prop_change` 等文本命令 |
| `/dev/socket/car_input_ctrl`（抽象名 `@car_input_ctrl`） | - | 输入控制内部通道 |
| `/dev/input/event0` | 0660，system:input | goodix 触摸屏 |
| `/dev/input/event1` | 0660，system:input | s3c 物理按键 |
| `/dev/i2c-1..4` | 0600，system | I2C 总线（板级测试） |
| `/dev/ttyFIQ0` | 0600，system | 控制台串口 |
| `/proc/bus/input/devices` | 0444 | 输入设备清单 |

> 除 `/dev/input` 与 `/dev/vehicle*`、`/dev/encrypt` 外，串口/socket 由系统服务占用；第三方应用请使用 CarService API。

---

## 10. 桌面应用常用接入示例

### 10.1 订阅数据 + 状态显示

```java
public class DeskCarClient extends ICarCallback.Stub {
    private final ICarService car;
    private Handler ui;

    public DeskCarClient(ICarService car, Handler ui) {
        this.car = car;
        this.ui = ui;
        Bundle info = new Bundle();
        info.putInt("cbk_set", 1 | 2 | 4); // Main + Radio + BT
        info.putStringArray("key_filter", new String[] {
                "state.", "media.", "canbus.steering", "bt.", "radio."
        });
        info.putString("name", "DeskCarClient");
        try {
            car.registerCallback(info, this);
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onCarCallback(int type, int what, Bundle data) {
        if (type == 1 && what == 1) {
            String key = data.getString("key");
            Object value = data.get("value");
            ui.obtainMessage(0, key + "=" + value).sendToTarget();
        }
    }

    @Override
    public int onCarGetClientData(int type, int what, Bundle data) {
        return 0;
    }
}
```

### 10.2 倒车自动切屏

```java
// 订阅 Main（cbk_set=1）
// 在 onCarCallback 中：
if (type == 1) {
    if (what == 3 && data.getInt("arg_int") == 524298) {
        // 进入倒车
    } else if (what == 4 && data.getInt("arg_int") == 524298) {
        // 退出倒车
    } else if (what == 0) {
        int to = data.getInt("app_to");
        // to==524298/524299/524300 表示切换到倒车/后视/前视
    }
}
```

或轮询：`Bundle b=new Bundle(); b.putInt("arg_int", 524298); car.request(1,9,b) > 0`。

### 10.3 读取方向盘角度 + 室外温度

```java
// 角度：注册 cbk_set=1，key_filter 含 "canbus."，
// 或在需要时 request(1,100) 读取 canbus.steering_value / canbus.max_steering_value / canbus.has_steering_value

// 室外温度：收到 android.car.action.OUT_TEMP sticky 广播后读取
// String temp = intent.getStringExtra("out_temp");
```

### 10.4 媒体卡片与按键

```java
// 媒体状态：订阅 cbk_set=1，key_filter=new String[]{"media."}
// 控制：广播
sendBroadcast(new Intent("android.car.action.MEDIA_CMD")
        .putExtra("cmd", "play_pause"));

// 或发送标准 KeyEvent（通过自身 onKeyDown 处理）
```

### 10.5 启动车机内置页面

```java
Intent i = new Intent("android.car.settings.AUDIO_SETTINGS");
i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
startActivity(i);

Intent f = new Intent("android.car.action.FACTORY_SETTING");
f.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
startActivity(f);
```

### 10.6 读取/写入全局键

```java
public static Object getCarValue(ICarService car, String key) {
    Bundle b = new Bundle();
    b.putString("key", key);
    if (car.request(1, 100, b) > 0) {
        return b.get("value");
    }
    return null;
}
```

### 10.7 使用提示

1. 回调运行在 Binder 线程，更新 UI 前请切主线程；回调函数内不要做耗时操作。
2. 退出页面时调用 `car.unregisterCallback(this)`。
3. `state.power` 为 0（关机）时部分界面/请求不响应，先在 `state.acc=1`、`state.power=1` 下操作。
4. 部分应用（收音机/媒体/设置）本身是系统应用，启动时可能自动切换来源或退出当前应用；在桌面里启动前可通过 `request(1,1)` 进入对应 `app_id` 以保持来源状态一致。
5. 采集车轮/车门/空调/雷达/胎压时，若全局数据键没有更新，可打开 carCanbus 对应页面查看（由车型模块直接解析 CAN 帧并显示）；`canbus.state.*` 与 `canbus.info.*` 键名已预留，可直接订阅。
6. GPS 定位需要 `ACCESS_FINE_LOCATION`；使用 `Location.getSpeed()` 获取车速时注意车速单位为 m/s（×3.6 得 km/h）。
7. 不要直接打开 `/dev/ttyS0`、`/dev/ttyS3`、`/dev/socket/goc_*` 等系统占用通道，避免与车机服务争用数据。
8. 修改系统设置（`set.*`）时优先使用 `request(1, 103)` 写数据键，可触发车机服务的实时处理；`content://carsetting/` 仅用于读取持久值/备份。
