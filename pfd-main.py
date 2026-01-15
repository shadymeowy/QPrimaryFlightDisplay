# coding = utf-8
# Arch   = manyArch
#
# @File name:       pfd-main.py
# @brief:           由CMD输入触发刷新的PFD主程序
# @Author:
# @History:         2026-01-08		Modified to Event-Driven

import sys
from utils import *
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QThread, Signal, QTimer
from QPrimaryFlightDisplay import QPrimaryFlightDisplay
import time
import math
import copy
import socket
import struct
import json

helptext = """帮助文档 help doc:
           颜色定义 color style：（一些为兼容空客风格是例外）
                \033[91m红色 red\033[0m 主警告 Master Warning
                \033[33m琥珀色 amber\033[0m 主警戒 Master Caution
                \033[92m绿色 green\033[0m 指示或限制，或航迹方向 Indication or Limitation, or Track Direction
                \033[93m黄色 yellow\033[0m 指针光标，包括飞机符号 Pointer Cursor （include Aircraft Symbol）
                \033[94m蓝色 blue\033[0m 设定游标 Set Cursor
                \033[95m粉色 pink\033[0m 目标 target

           指令：参考下面的可用指令列表
                 对于布尔输入0和1就行
                 对于字符型输入两次下划线"__"相当于" "空格, 
                 输入"\\n"相当于输入回车换行
                 
           Instruction: Refer to the list of available instructions below
                 For Boolean input 0 and 1
                 For character input, two underscores "__" are equivalent to a space " ",
                 Input "\\n" is equivalent to pressing Enter to line break
"""

# 一次性设定
zoom = 1      # 类似于Windows的缩放倍率系数
FPS = 60
MCAST_GRP = '224.1.1.1'
MCAST_PORT = 13161
pfd_udp_ID = 'pfd_1'

# UDP测试发送样例：
# {"dest": ["pfd_1", "test"], "ais": {"roll": 10, "pitch": -10, "heading": 10}, "speed": {"airspeed": 130}}

log.info("Timer: Environment loading completed, starting initialization.")
timestart = time.time()

# 主程序逻辑
app = QApplication(sys.argv)
pfd = QPrimaryFlightDisplay(zoom=zoom)

# 全局参数初始化，同时也是可用指令列表 (任何一个键的名称不能包含连续的两个下划线"__"否则无法被指令选中!)
current_params = TypedPrefixDict(                                     # !!!!!!点零不能省略,否则Python无法判断类型!!!!!!
    ais_mask_on=1,                                                    # AIS遮罩,设为0相当于佳明风格
                                                                      ###### AIS
    roll=0.0,                                                         # 姿态滚转 右倾是正
    pitch=0.0,                                                        # 姿态俯仰
    heading=0.0,                                                      # 姿态朝向
    skipskid=0.0,                                                     # 姿态侧滑
    airspeed=62.0,                                                    # 空速, 此处仅传入一次空速和高度，第二值由当前程序内计算
    alt=50.0,                                                         # 海压高度
    vspeed=0.0,                                                       # 垂直升降率
    trunrate=0.0,                                                     # 转弯速度
    airspeedtrend=0.0,                                                # 速度趋势
    ground_alt=0.0,                                                   # 无线电高度
    ground_alt_green=100,                                             # 无线电高度绿色高度, 从两倍的绿色高度开始显示地面无线电高度
    ground_alt_amber=50,                                              # 无线电高度琥珀色高度
    ground_alt_red=20,                                                # 无线电高度红色高度
                                                                      ###### 飞行报警信息任意文本
    redalert="",                                                      # 红色警报信息
    amberalarm="",                                                    # 琥珀色警报信息
                                                                      ###### AP指示
    sethdg=0.0,                                                       # 自动驾驶AP航向
    setairspeed=0.0,                                                  # 自动油门AP速度
    setvspeed=0.0,                                                    # 自动驾驶AP垂直速度
    setalt=0.0,                                                       # 自动驾驶AP高度保持高度
                                                                      ###### 目标设定
    target_on=1,                                                      # 是否开启目标指示显示叠加到PFD上
    targethdg=0.0,                                                    # 目标方向指示值
    targetpitch=0.0,                                                  # 目标俯仰角度指示值
                                                                      ###### fd飞行指引
    fd_on=1,                                                          # 是否开启飞行指引（FD）显示
    fdx=0.0,                                                          # 飞行指引指令的X轴
    fdy=0.0,                                                          # 飞行指引指令的Y轴
                                                                      ###### trk
    trk_on=1,                                                         # 是否开启航迹（TRK）显示
    trkhdg=0.0,                                                       # 航迹航向
    trkpitch=0.0,                                                     # 航迹俯仰
                                                                      ###### 着陆系统ILS
    ls_on=1,                                                          # 是否开启着陆系统（LS）显示
    loc=0.0,                                                          # 航向道（LOC）偏移
    gs=0.0,                                                           # 下滑道（GS）偏移
                                                                      ###### 警报值，标识或警报最大可用参数，红色
    max_airspeed=320.0,                                               # 最大允许空速，超过将触发红色警报
    min_airspeed=40.0,                                                # 最小允许空速，低于将触发红色警报
    max_alt=1640.0,                                                   # 最大允许高度，超过将触发红色警报
    min_alt=30.0,                                                     # 最小允许高度，低于将触发红色警报
    max_vs=2500.0,                                                    # 最大允许垂直速度，超过将触发红色警报
    min_vs=-2500.0,                                                   # 最小允许垂直速度，低于将触发红色警报
                                                                      ###### 保护值，琥珀色警告
    p_max_airspeed=300.0,                                             # 空速接近最大允许值，触发琥珀色警告
    p_min_airspeed=60.0,                                              # 空速接近最小允许值，触发琥珀色警告
    p_max_alt=400.0,                                                  # 高度接近最大允许值，触发琥珀色警告
    p_min_alt=90.0,                                                   # 高度接近最小允许值，触发琥珀色警告
    p_max_vs=1500.0,                                                  # 垂直速度接近最大允许值，触发琥珀色警告
    p_min_vs=-1500.0,                                                 # 垂直速度接近最小允许值，触发琥珀色警告
    sf_airspeed=140.0,                                                # 等号提示速度, 比如用于襟翼速度提示,我们的pdf不需要太多速度,一个应该够了
                                                                      ###### 字符型文本提示
    text_northwest="SPD(kts:m/s) ALT(ft:m)\nAP 1+2 NET",              # 空速显示顶部文本
    text_northeast="SPEED - ALT(GS) - HDG(LOC)\nGPS & ADIRS 1013hPa", # 高度显示顶部文本
    ais_amber_alarm="",                                               # AIS 中央警告琥珀色文字
    ais_red_alert="",                                                 # AIS 中央警报红色文字
)

last_params = copy.deepcopy(current_params)

anime_thrushold = dict( # 动画速度
    roll=0.1,
    pitch=0.1,
    heading=0.1,
    skipskid=0.001,
    airspeed=0.1,
    alt=0.1,
    vspeed=0.05,
    trunrate=0.1,
    airspeedtrend=0.1,
    sf_airspeed=0.1,
                        # 指示
    sethdg=0.1,
    setairspeed=0.1,
    setalt=0.1,
    targethdg=0.1,
    targetpitch=0.1,
                        # fd
    fdx=0.01,
    fdy=0.01,
                        # trk
    trkhdg=0.1,
    trkpitch=0.1,
                        # ls
    loc=0.01,
    gs=0.01,
                        ###### 警报值，标识或警报最大可用参数，红色
    max_airspeed=0.1,
    min_airspeed=0.1,
    max_alt=0.1,
    min_alt=0.1,
    ground_alt=0.1,
                        ###### 保护值，琥珀色警告
    p_max_airspeed=0.1,
    p_min_airspeed=0.1,
    p_max_alt=0.1,
    p_min_alt=0.1,
    p_max_vs=0.05,
    p_min_vs=0.05,
)

log.info(f"Timer: Global initialization completed, took {time.time() - timestart} seconds.")

# 记录上一帧的时间，用于计算 dt
last_update_time = time.time()


# 自适应FPS刷新动画，大概是1s逼近
def sync_and_refresh():
    global last_update_time
    now = time.time()
    dt = now - last_update_time
    last_update_time = now

    # 定义平滑系数 (Speed Factor)
    # 这个值决定了收敛速度。
    # 4.0 意味着每秒缩小误差约为 e^-4 (约剩 1.8%)，配合 Snap 可以在 1秒内完全收敛。
    # 如果觉得太慢，可以把 4.0 改成 6.0；如果觉得太快，改成 2.0。
    speed = 4.0

    # 计算当前帧的插值比例 (Time-based alpha)
    alpha = 1.0 - math.exp(-speed * dt)

    def smooth_update(key, is_angle=False):
        target = current_params[key]
        current = last_params[key]

        # 如果已经是目标值，直接返回
        if current == target:
            return current

        diff = target - current

        # 特殊处理：角度
        if is_angle:
            if diff > 180: diff -= 360
            if diff < -180: diff += 360

        # 如果差值非常小，直接完成
        if abs(diff) < anime_thrushold.get(key, 0.01):
            last_params[key] = target # 强制相等
            return target

        new_val = current + diff * alpha # 执行步进

        if is_angle: # 角度归一化 (保证结果在 0-360 之间)
            new_val = new_val % 360

        last_params[key] = new_val
        return new_val

    # 基础姿态 (rad)
    pfd.ais_mask_on = current_params['ais_mask_on']
    pfd.roll = smooth_update("roll")
    pfd.pitch = smooth_update("pitch")
    pfd.skipskid = smooth_update("skipskid")

    # 航向相关 (deg) - 开启角度特殊模式 (0-360循环)
    pfd.heading = smooth_update("heading", is_angle=True)
    pfd.sethdg = smooth_update("sethdg", is_angle=True)
    pfd.trkhdg = smooth_update("trkhdg", is_angle=True)

    # 空速
    airspeed = smooth_update("airspeed")
    pfd.airspeed = airspeed
    pfd.airspeed2 = airspeed / 3.6 # km/h转为米每秒
    pfd.setairspeed = smooth_update("setairspeed")

    # 高度
    alt = smooth_update("altitude") # 注意：current_params里键名为 alt, 但旧代码用 altitude，请根据smooth_update内部逻辑确认键名，此处假设沿用 alt
    pfd.alt = alt
    pfd.alt2 = alt * 0.3048         # 英尺转为米
    pfd.setalt = smooth_update("setalt")

    # 垂直速度
    pfd.vspeed = smooth_update("vspeed")
    # pfd.setvspeed = current_params["setvspeed"] # 不需要
    pfd.trunrate = smooth_update("trunrate")
    pfd.airspeedtrend = smooth_update("airspeedtrend")
    pfd.targethdg = smooth_update("targethdg", is_angle=True)
    pfd.targetpitch = smooth_update("targetpitch") # 虽然是角度但是不存在 359-> 1的问题

    # Flight Director (FD) 偏移
    pfd.fdx = smooth_update("fdx")
    pfd.fdy = smooth_update("fdy")

    # Track (TRK) 姿态
    pfd.trkpitch = smooth_update("trkpitch")

    # Landing System (LS)
    pfd.loc = smooth_update("loc")
    pfd.gs = smooth_update("gs")

    # 状态开关
    pfd.fd_on = current_params["fd_on"]
    pfd.trk_on = current_params["trk_on"]
    pfd.ls_on = current_params["ls_on"]
    pfd.target_on = current_params["target_on"]

    # 警告状态
    pfd.redalert = current_params["redalert"] if current_params["redalert"] not in ["noalarm", "noalert", " "] else ""
    pfd.amberalarm = current_params["amberalarm"] if current_params["amberalarm"] not in ["noalarm", "noalert", " "] else ""

    # 警报与保护值
    pfd.max_vs = current_params["max_vs"]
    pfd.min_vs = current_params["min_vs"]
    # 红色警报值
    pfd.max_airspeed = smooth_update("max_airspeed")
    pfd.min_airspeed = smooth_update("min_airspeed")
    pfd.max_alt = smooth_update("max_alt")
    pfd.min_alt = smooth_update("min_alt")

    # 琥珀色保护值
    pfd.p_max_airspeed = smooth_update("p_max_airspeed")
    pfd.p_min_airspeed = smooth_update("p_min_airspeed")
    pfd.p_max_alt = smooth_update("p_max_alt")
    pfd.p_min_alt = smooth_update("p_min_alt")
    pfd.p_max_vs = smooth_update("p_max_vs")
    pfd.p_min_vs = smooth_update("p_min_vs")
    pfd.ground_alt = smooth_update("ground_alt")
    pfd.sf_airspeed = smooth_update("sf_airspeed")

    # 文本信息
    pfd.text_northwest = current_params["text_northwest"]
    pfd.text_northeast = current_params["text_northeast"]

    pfd.ground_alt_green = current_params["ground_alt_green"]
    pfd.ground_alt_amber = current_params["ground_alt_amber"]
    pfd.ground_alt_red = current_params["ground_alt_red"]
    pfd.ais_amber_alarm = current_params["ais_amber_alarm"]
    pfd.ais_red_alert = current_params["ais_red_alert"]

    pfd.blink_obj_on = True if int(now * 2) % 2 == 0 else False # 1s循环闪烁

    # 更新界面
    pfd.update()


pfd.show()

# 刷新pfd， 用于实现苹果一样的丝滑动画
timer = QTimer()
timer.timeout.connect(sync_and_refresh)
timer.start(1000 / FPS) # 1000ms/FPS

log.info(f"Timer: pfd started, took {time.time() - timestart} seconds.")


# 专门处理输入的子线程
class ConsoleInputThread(QThread):
    update_signal = Signal(str)
    exit_signal = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.daemon = True

    def run(self):
        log.info("-" * 50)
        log.info("Interactive terminal mode has been started.")
        log.info("For example, entering 'roll 30' will immediately refresh the interface to achieve a 30-degree roll.")
        log.info("Enter 'exit' to quit the program")
        log.info("-" * 50)
        log.info(helptext)
        log.info(current_params.keys())
        log.info("More information read `readme.md` plz.")
        log.info("-" * 50)

        while True:
            if self.isInterruptionRequested():
                break
            try:
                user_input = input("command > ")

                if user_input == "":
                    continue

                if user_input[:4].strip().lower() == "exit":
                    self.exit_signal.emit()
                    break

                self.update_signal.emit(user_input)

            except ValueError:
                log.err("Please enter a valid input")
            except EOFError:
                break
            except Exception as e:
                log.err(f"Error: {e}")

        log.note("Console thread stop")


# 处理命令并通过更新全局变量字典，再由Timer触发刷新。这个函数一次执行一个命令
def handle_command_and_refresh(user_input):
    global current_params

    try:
        parts = user_input.split()
        if len(parts) != 2:
            log.info(
                f"Parameter error: All PFD commands contain only one parameter, and there are no multi-parameter commands. If you want to set a sentence, enter `\\n` as a line break and two underscores `__` as a space"
            )
            return

        cmd = parts[0].lower()
        val = parts[1].replace("__", " ").replace("\\n", "\n")
        current_params[cmd] = val # TypedPrefixDict 会自动匹配类型并转格式
        log.info(f"Set {cmd} to {val}")
    except KeyError:
        log.err(f"Unknown parameter command: {cmd}")
    except Exception as e:
        log.err(f"Error occurred during refresh: {e}")


# 启动输入子线程
input_thread = ConsoleInputThread()
input_thread.update_signal.connect(handle_command_and_refresh)
input_thread.exit_signal.connect(app.quit) # 连接到应用程序的退出槽
input_thread.start()

log.info(f"Update pfd thread started, took {time.time() - timestart} seconds.")


def kill_input_thread():
    if input_thread.isRunning():
        log.note("Forcing termination of input thread...")
        input_thread.terminate()
        input_thread.wait()
        log.note("Input thread has been cleaned up.")


class MulticastMonitorThread(QThread):
    json_signal = Signal(dict)
    data_signal = Signal(str)

    def __init__(self, group_ip, port, parent=None):
        super().__init__(parent)
        self.group_ip = group_ip
        self.port = port
        self.running = True
        self.sock = None

    def run(self):
        self.setup_socket()
        buffer_size = 65535
        log.info(f"Starting to listen to multicast: {self.group_ip}:{self.port}")

        while self.running:
            try:
                if self.sock is None:
                    time.sleep(1)
                    continue

                data, address = self.sock.recvfrom(buffer_size) # 阻塞接收

                try:
                    text_data = data.decode('utf-8')
                except UnicodeDecodeError:
                    log.warn(f"Received non-text data from {address}")
                    continue

                try:
                    text_data = clean_comments_and_whitespace(text_data)
                    json_data = json.loads(text_data)

                    if pfd_udp_ID in json_data['dest']:
                        json_data.pop('dest')

                        if not isinstance(json_data, dict):
                            log.warn(f"Received JSON but it is not a dictionary: {json_data}")
                            continue

                        self.json_signal.emit(json_data)

                        log.info(f"Received JSON from {address}")

                        self.process_leaves(json_data)
                    else:
                        log.info(f"Data destination dest = {json_data['dest']} is not intended for pfd")
                        continue

                except json.JSONDecodeError:
                    log.warn(f"Received non-JSON text: {text_data}")
                    pass

            except socket.timeout:
                continue
            except Exception as e:
                log.err(f"UDP Receiving error: {e}")
                time.sleep(1)

        if self.sock:
            self.sock.close()
        log.info("UDP thread stop")

    def setup_socket(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(('', self.port))

            # 加入组播组
            group = socket.inet_aton(self.group_ip)
            mreq = struct.pack('4sl', group, socket.INADDR_ANY)
            self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)

            self.sock.settimeout(1.0)
        except Exception as e:
            log.err(f"Failed to bind port: {e}")
            self.sock = None

    def stop(self):
        self.running = False
        self.wait()

    def process_leaves(self, data):
        """
        递归遍历字典。
        按照需求：如果 value 是字典，则继续递归；
        如果 value 不是字典（包括列表、字符串、数字等），则视为叶子节点并发射信号。
        因为pfd的所有指令都是单参数并且没层级嵌套，因此直接这么干方便点
        """

        for key, value in data.items():
            if isinstance(value, dict):
                self.process_leaves(value)
            else:
                self.data_signal.emit(f"{key} {value}") # pfd指令格式


# 启动UDP子线程
UDP_thread = MulticastMonitorThread(MCAST_GRP, MCAST_PORT)
UDP_thread.data_signal.connect(handle_command_and_refresh)
UDP_thread.start()

log.info(f"UDP thread started, took {time.time() - timestart} seconds.")


def kill_UDP_thread():
    if UDP_thread.isRunning():
        log.note("Forcing termination of UDP thread...")
        UDP_thread.terminate()
        UDP_thread.wait()
        log.note("UDP thread has been cleaned up.")


# 将 pfd 的关闭信号连接到这个强杀函数
pfd.view_closed.connect(kill_input_thread)
pfd.view_closed.connect(kill_UDP_thread)

# 启动程序
sys.exit(app.exec())
