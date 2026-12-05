[English](README.md) | **中文**

# micro:bit v2 贪吃蛇

[![MicroPython](https://img.shields.io/badge/MicroPython-v2-blue.svg)](https://micropython.org)
[![micro:bit v2](https://img.shields.io/badge/micro%3Abit-v2-green.svg)](https://microbit.org)
[![License: GPLv3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

面向 **micro:bit v2** 的双人贪吃蛇：一块 **GamePad 扩展板**加**两块 SSD1306 OLED**
——一块画棋盘，一块显示分数、计时与连击。

整个游戏跑在一个协作式主循环里（没有线程，也没有 `sleep()`），所以倒计时、
食物闪烁和提示音同时进行时，摇杆依然随时响应。

[![观看演示](https://i.ytimg.com/vi/wsjEH_T6nhI/hqdefault.jpg)](https://youtu.be/wsjEH_T6nhI)

*演示视频：游戏在真机上跑起来的样子——两块 OLED、连击音效和结算画面。*

![游戏状态](docs/fsm.png)

---

## 目录

- [特性](#特性)
- [硬件](#硬件)
- [引脚分配](#引脚分配)
- [操作](#操作)
- [双人模式](#双人模式)
- [快速上手](#快速上手)
- [摇杆校准](#摇杆校准)
- [仓库结构](#仓库结构)
- [构建可烧录副本](#构建可烧录副本)
- [可调参数](#可调参数)
- [设计要点](#设计要点)
- [项目状态](#项目状态)
- [参与贡献](#参与贡献)
- [许可](#许可)

---

## 特性

- **32 × 16 棋盘**画在 128 × 64 OLED 的上半屏；每格是 4 × 2 像素块，整块棋盘正好占
  128 × 32。
- **同一 I2C 总线上的两块屏**（0x3C 与 0x3D）：A 屏画棋盘，B 屏做仪表盘。
- **模拟摇杆转向**，带死区，且每一步只认第一次转向，快速甩杆也不会 180° 掉头撞自己。
- **连击系统**：时间窗内连吃 5 颗，+20 分并缩短每步间隔；B 屏显示 `COMBO n/5`。
- 单机 **三档速度**，双人 **60 秒无线电对战**。
- **三路反馈**：彩灯按事件变色、震动马达、音调随连击升高的 PWM 蜂鸣。三者都是
  非阻塞的——只登记一个截止时刻，由 `tick()` 到点关闭。

## 硬件

| 部件 | 说明 |
| --- | --- |
| micro:bit v2 | 需要 v2（内存更大，带扬声器与麦克风） |
| GamePad 扩展板 | 引出全部引脚，带摇杆与方向键 |
| 2 × SSD1306 OLED，128 × 64，I2C | 地址 0x3C 与 0x3D，接在同一条总线 |
| 2 × AAA 电池 或 USB 供电 | 调试时用 USB 即可 |

两块屏并联在一条总线上，靠 I2C 地址区分。若两块模块出厂都是 0x3C，把其中一块的
地址跳线（或 `SA0` 焊盘）改到 0x3D。

## 引脚分配

| 信号 | micro:bit 引脚 | 行为 |
| --- | --- | --- |
| 摇杆 X / Y | P0 / P1 | 模拟输入，0–1023 |
| 方向键 上 / 右 / 下 / 左 | P13 / P11 / P15 / P5 | 数字输入，上拉，**低电平有效** |
| OLED SDA / SCL | P20 / P19 | I2C，100 kHz，地址 0x3C 与 0x3D |
| RGB 灯 R / G / B | P9 / P14 / P16 | **共阳极**，PWM 0–1023，反相 |
| 震动马达 | P8 | 数字输出，高电平有效 |
| 蜂鸣器 | P12 | PWM 音调；板载扬声器不响 |

其中两处最容易踩坑：

- RGB 是**共阳极**，引脚是在灌电流。所以越亮占空比越低，代码写的是
  `write_analog(1023 - level)`。
- 每一次发声都必须写 `pin=P12`。`music.pitch()` 默认走板载扬声器，而它并没有接到
  GamePad 的蜂鸣器上。

## 操作

| 界面 | 输入 | 动作 |
| --- | --- | --- |
| 开机首屏 | 摇杆或方向键 **上** | 进入单人 |
| 开机首屏 | 方向键 **左** | 进入双人（等待无线电） |
| 选难度 | **上 / 右 / 下** | 慢 / 中 / 快 |
| 选难度 | **左** | 回到首屏 |
| 游戏中 | 摇杆 | 转向（每步只认第一次） |
| 游戏中 | 摇杆 **上** 按住 1 秒 | 暂停 |
| 暂停中 | **上** | 继续 |
| 暂停中 | **下** | 放弃并回首屏 |
| 结算屏 | **下** 按住 0.5 秒 | 回首屏 |

菜单读方向键，转向只认摇杆。双人时两块板都要按 **下** 确认连接（15 秒超时）；
结算屏若对方无应答，再按 **下** 直接退出。

## 双人模式

两块板是对等节点，没有主机。

1. 两块板都在首屏按 **左**：各自打开无线电，频道 **7**，屏幕显示
   `PRESS DOWN TO CONFIRM`。
2. 两块板都按 **下**。每块每 400 ms 广播一次握手字符串 `G`，直到收到对方。
3. 双方就绪后无线电**关闭**，两块板同一起点倒计时开局。比赛期间不发任何数据，
   所以两块板不会互相干扰。
4. 结束时每块板每 600 ms 广播一次 `E<分数>`，最多再补发五次，直到收到对方分数。
   结算屏显示 `YOU WIN`、`YOU LOSE`、`DRAW` 或 `NO REPLY`。

15 秒内没握上手，屏幕显示 `LINK FAILED`，回到菜单。

## 快速上手

从一块空的 micro:bit 开始，到游戏在板子上跑起来为止。每一步都依赖上一步。

### 需要准备什么

- **micro:bit v2** —— v1 只有 16 kB RAM，跑不了这个游戏
- 带摇杆和方向键的 **GamePad 扩展板**
- **两块 SSD1306 128 × 64 OLED 屏**（I2C，地址 `0x3C` 与 `0x3D`）
- 2 节 AAA 电池装在电池盒里，或者 USB 供电
- 一根 USB **数据线**（只能充电的线插上不会出现盘符）
- **Chrome 或 Edge**，网页编辑器要用 WebUSB（Firefox、Safari 不支持）

### 1. 用网页编辑器刷入

不用下载固件，也不用装任何软件。用 **Chrome 或 Edge** 打开
<https://python.microbit.org/>（编辑器通过 WebUSB 直接连板子），插上 USB
**数据线**，点 **Connect** 连上板子。

点一次 **Send to micro:bit**：编辑器会把 MicroPython 运行环境和你的程序一起
写进板子，所以刚拆封的板子不需要任何额外准备。如果按钮是灰的，通常是浏览器
不是 Chromium 内核，或者用的是只能充电的线。

> 这条路不走「我的电脑里出现 MICROBIT 盘」那套流程。想拖 `.hex` 文件的话，
> 编辑器的 **Save** 菜单仍然可以导出。

### 2. 接好硬件

把 micro:bit 金手指插进 GamePad 的边缘接口，LED 点阵朝自己；两块屏插到
I2C 接口上；最后接电源。两块屏共用 SDA = P19、SCL = P20，只有地址不同，
详见 [引脚分配](#引脚分配)。

### 3. 把游戏放到板子上

板子上电后执行的是 `main.py`，而它按**文件名**导入另外两个驱动，所以三个
文件都必须以完全一致的名字出现在板子上：

| 仓库里的文件 | 板子上的名字 | 怎么放 |
| --- | --- | --- |
| `src/main.py` | `main.py` | 可读版游戏，直接粘进编辑器 |
| `src/ssd1306.py` | `ssd1306.py` | I2C 驱动，加进板子的文件系统 |
| `src/ssd1306_text.py` | `ssd1306_text.py` | 5 × 5 文字，加进板子的文件系统 |
| `src/calib.example.py` | `calib.py` | 可选，按板子填数值，见 [摇杆校准](#摇杆校准) |
| `tools/calibrate/*.py` | 同上三个名字 | 测量工具，会覆盖游戏 |
| `dist/*.py` | 同上三个名字 | 精简版，会覆盖可读版 |

**程序：** 打开 `src/main.py`，把内容粘进编辑器，点 **Send to micro:bit**。
游戏本体到这里就装好了。

**驱动：** 打开编辑器菜单里的 **Load/Save → Files**，把 `ssd1306.py` 和
`ssd1306_text.py` 拖进列表（或点 *Add a file to the filesystem* 选择文件）。
文件会直接写进板子，状态栏会显示剩余空间。再点一次 **Send to micro:bit**，
让板子带着这两个模块重启。

**应该看到什么：** 一声短促的开机音，A 屏出现主菜单，B 屏是计分面板。推一下
摇杆往上就能开始单人局。

> 板子上永远只有一个 `main.py`：游戏、测量工具、精简版都用这个名字，装其中
> 一个就会覆盖另一个；两个驱动不受影响，会一直留在板子上。

<details>
<summary>更喜欢命令行？</summary>

电脑上有 Python 3 和 `mpremote`（`pip install mpremote`）时，也可以不用浏览器
直接拷这三个文件：

```bash
mpremote cp src/main.py :main.py
mpremote cp src/ssd1306.py :ssd1306.py
mpremote cp src/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

</details>

## 摇杆校准

每块 GamePad 的摇杆静止值都略有不同，有些板子的某个轴还是反的。与其按板子
出两份固件，游戏统一从模拟量中点 `512` 出发、死区 `70`——对大多数板子已经够
用：开发时用的两块板静止在 `493 / 523` 和 `529 / 530`，都落在死区之内。

出现下面两种情况时才需要量一块板：

- 手没碰摇杆，蛇自己会漂
- 方向是反的（推上显示 `DOWN`、推左显示 `RIGHT`）

### 运行测量工具

工具和游戏用同样的三个文件名，所以它就是把游戏换掉：把
`tools/calibrate/main.py` 粘进编辑器，点 **Send to micro:bit**。板子上已有的两个
驱动会继续用——文件夹里另带一份驱动，只是为了让这个工具能单独刷。

<details>
<summary>更喜欢命令行？</summary>

```bash
mpremote cp tools/calibrate/main.py :main.py
mpremote cp tools/calibrate/ssd1306.py :ssd1306.py
mpremote cp tools/calibrate/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

</details>

1. 前 3 秒 B 屏显示 `1 KEEP STILL`，手离开摇杆。
2. 之后显示 `2 PUSH ROUND`：把摇杆慢慢推满一整圈，让工具看到量程的各个角。
3. A 屏画一个跟着摇杆走的十字；B 屏显示实时的中值和两个方向的量程。
4. 在第二阶段按 **DOWN** 冻结数字（`X-CTR`、`Y-CTR` 和两个量程），同时会
   打印到串口。再按一次 **DOWN** 继续，按 **UP** 从头量一遍。

### 填写 calib.py

把 `src/calib.example.py` 复制成 `calib.py`，然后改这五个值。

```python
# calib.py
XC = 529      # X 中值 —— 工具上的 X-CTR
YC = 530      # Y 中值 —— 工具上的 Y-CTR
DEAD = 70     # 小于这个偏移量就当没动
XF = 0        # 1 = X 轴反向（十字走反方向）
YF = 1        # 1 = Y 轴反向
```

用 **Load/Save → Files** 放到板子上、和 `main.py` 摆在一起，再点一次
**Send to micro:bit**。在编辑器里把它当成项目文件加进去也可以。

<details>
<summary>更喜欢命令行？</summary>

```bash
mpremote cp calib.py :calib.py
mpremote cp src/main.py :main.py
mpremote reset
```

</details>

`main.py` 用 `try` 导入 `calib`，文件不存在时静默保留默认值，所以同一份
源码在没校准的板子上也能跑。

## 仓库结构

```
.
├── src/                     跑在 micro:bit 上的代码
│   ├── main.py              游戏本体 —— 单循环、无 sleep()
│   ├── ssd1306.py           单块 OLED 的最小 I2C 驱动
│   ├── ssd1306_text.py      在驱动上加 5 × 5 点阵文字
│   └── calib.example.py     每块板的摇杆中值；复制成 calib.py 再改
├── tools/                   跑在电脑上的代码（calibrate/ 除外）
│   ├── build.py             生成去注释、改名的副本到 dist/
│   ├── build_flash.py       它调用的去注释与缩短标识符模块
│   └── calibrate/           摇杆测量工具 —— 烧到板子上跑，不是游戏
│       ├── main.py          两块屏显示实时位置、量程与中值
│       ├── ssd1306.py       与 src/ 相同，放这里是为了单独可用
│       └── ssd1306_text.py  与 src/ 相同的文字模块
├── docs/                    背景材料
│   ├── BUILDING.md          两个构建工具的用法，以及每个文件该放哪
│   ├── CALIBRATION.md       一步步量板子、填 calib.py
│   └── fsm.png              七个状态的状态机图
├── dist/                    tools/build.py 的产物 —— 生成物，不入库
├── .github/                 Issue 与 PR 模板
├── CONTRIBUTING.md          怎么报 bug、怎么提改动
├── LICENSE                  GPL-3.0
├── README.md                英文版（本文件）
└── README.zh-CN.md          中文版
```

## 构建可烧录副本

可读源码约 70 KB，精简版约 12 KB，板子上的空间会宽松很多，日常留在板子上的
就是精简版。

```bash
python tools/build.py
```

每个文件该放在哪、打印出来的体积怎么读、构建失败怎么查，都写在
[docs/BUILDING.md](docs/BUILDING.md) 里。

脚本会去注释、缩短标识符，并且先编译每个产物再落盘——所以压缩出问题会在电脑
上报错，而不是在板子上崩。产物是 `dist/main.py`、`dist/ssd1306.py` 和
`dist/ssd1306_text.py`，还是同样三个名字：

```bash
mpremote cp dist/main.py :main.py
mpremote cp dist/ssd1306.py :ssd1306.py
mpremote cp dist/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

`src/calib.py` 不参与构建：它是每块板自己的数据，烧一次就留在板子上。加
`--plain` 则只去注释、不缩短标识符。

## 可调参数

常量都在 `src/main.py` 开头：

| 常量 | 含义 |
| --- | --- |
| `JOY_XC`、`JOY_YC`、`JOY_DEAD`、`JOY_XF`、`JOY_YF` | 摇杆中值、死区、轴反向 |
| `SPEED` | 单机各难度的每步间隔（`380 / 280 / 240` ms） |
| `SPEED_2P` | 双人每步间隔（`270` ms） |
| `FOOD_SCORE` | 每颗食物得分（`5`） |
| `COMBO_NEED`、`COMBO_BONUS`、`COMBO_UP`、`COMBO_MS` | 连击所需颗数、奖励分、提速、时间窗 |
| `LIMIT`、`LIMIT_2P` | 单局时长（`0` = 无限，双人为 `60` 秒） |
| `RG` | 双人无线电频道（`7`） |

## 设计要点

- **一个循环、一个状态变量。** `st` 决定当前是七块屏里的哪一块。每一圈只读一次时钟、
  清掉到期的反馈，然后只跑一个分支——其余六个不花任何开销。
- **两块屏共用一个显存。** 513 字节画一次，轮流推给 0x3C 与 0x3D。两块缓冲再加上
  64 节蛇身，128 kB 内存里放不下；共用缓冲才让第二块屏几乎不占成本。
- **蛇身是环形缓冲。** 两个 `bytearray` 存坐标，蛇变长也不增加内存。

## 项目状态

游戏跑在写作与调试时的那套硬件上：GamePad 扩展板加两块 SSD1306 OLED。别的摇杆只在
中心点和轴向有差别，那正是 `calib.py` 的用途。

- `src/` 是可读版本——用来阅读、修改，或直接传到板子上。
- `dist/` 由 `tools/build.py` 生成，不入库。
- 双人模式需要两块同类板子，且在同一无线电频道 7。
- 未包含：录音音效、最高分存档、移植到其他板子。

## 参与贡献

欢迎提 bug 和小 PR，见 [CONTRIBUTING.md](CONTRIBUTING.md)。代码守两条规则：不用
`sleep()`，任何东西都不阻塞主循环。

## 许可

Copyright (C) 2026 TANG Jiayi, JIANG Nan, LIU Siyan, ZHOU Chengcheng。

本项目是自由软件，采用 **GNU 通用公共许可证第三版**（GPL-3.0），完整条文见
[LICENSE](LICENSE)。

具体来说：

- **可以**：运行、阅读、修改、再分发，商用也可以。
- **分发修改版**：必须继续用 GPL 授权，并且要让拿到的人能取到源码；把改过的
  版本刷进板子再送人，也算分发。
- **自己用**：在家里或教室里自己玩、自己改，没有任何要求——不用登记、不用付费、
  也不用公开任何东西。
- **无担保**：程序按现状提供，作者不对运行结果负责。

两块屏的驱动和构建脚本同样适用这份许可，所以别人对它们的改进也会继续公开。
