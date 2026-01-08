# coding = utf-8
# Arch   = manyArch
#
# @File name:       example-dronekit-event-driven.py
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

log.info("环境载入完成，开始初始化。")
timestart = time.time()

# 主程序逻辑
app = QApplication(sys.argv)
pfd = QPrimaryFlightDisplay()

# 全局参数初始化
current_params = PrefixDict(roll=0.0, pitch=0.0, heading=0.0, airspeed=10.0, altitude=0.0, vspeed=0.0, battery=50.0, zoom=1, arm=1, skipskid=0)
last_params = PrefixDict(roll=0.0, pitch=0.0, heading=0.0, airspeed=10.0, altitude=0.0, vspeed=0.0, battery=50.0, zoom=1, arm=1, skipskid=0)

current_str_params = PrefixDict(airspeed_top="", airspeed_bottom="", altitude_top="", altitude_bottom="", text_southwest="", text_southeast="")

log.info(f"全局初始化完成，耗时  {time.time() - timestart} 秒。")

# 记录上一帧的时间，用于计算 dt
last_update_time = time.time()


# 自适应FPS刷新动画，大概是1s逼近
def sync_and_refresh():
    global last_update_time
    now = time.time()
    dt = now - last_update_time
    last_update_time = now

    # 防止第一帧 dt 过大导致跳变，或者 dt 为 0
    if dt > 0.1: dt = 0.02

    # 2. 定义平滑系数 (Speed Factor)
    # 这个值决定了收敛速度。
    # 4.0 意味着每秒缩小误差约为 e^-4 (约剩 1.8%)，配合 Snap 可以在 1秒内完全收敛。
    # 如果觉得太慢，可以把 4.0 改成 6.0；如果觉得太快，改成 2.0。
    speed = 4.0

    # 计算当前帧的插值比例 (Time-based alpha)
    # 公式：alpha = 1 - e^(-speed * dt)
    alpha = 1.0 - math.exp(-speed * dt)

    # 定义不同参数的收敛阈值 (当误差小于此值时，直接设为目标值)
    # 不同的单位需要不同的精度，比如 radians 很小，altitude 很大
    thresholds = {
        "roll": 0.001,    # rad 滚转
        "pitch": 0.001,   # rad 俯仰
        "heading": 0.1,   # deg 航向
        "airspeed": 0.1,  # unit 空速
        "altitude": 0.1,  # unit 高度
        "vspeed": 0.05,   # unit 垂直速度
        "battery": 0.1,   # percentage 电池电量
        "skipskid": 0.001 # 侧滑,大概是0~1
    }

    # --- 核心平滑逻辑函数 ---
    def smooth_update(key, is_angle=False):
        target = current_params[key]
        current = last_params[key]

        # 如果已经是目标值，直接返回
        if current == target:
            return current

        # 计算差值
        diff = target - current

        # 特殊处理：角度环绕 (Heading)
        # 如果差值超过 180度，说明应该走另一边
        if is_angle:
            if diff > 180: diff -= 360
            if diff < -180: diff += 360

        # 钳位判断 (Snap): 如果差值非常小，直接完成
        if abs(diff) < thresholds.get(key, 0.01):
            last_params[key] = target # 强制相等
            return target

        # 执行平滑步进
        new_val = current + diff * alpha

        # 角度归一化 (保证结果在 0-360 之间)
        if is_angle:
            new_val = new_val % 360

        last_params[key] = new_val
        return new_val

    # --- 3. 更新 last_params 并赋值给 pfd ---

    # 姿态 (rad)
    pfd.roll = smooth_update("roll")
    pfd.pitch = smooth_update("pitch")

    # 航向 (deg) - 开启角度特殊模式
    pfd.heading = smooth_update("heading", is_angle=True)

    # 飞行数据
    airspeed = smooth_update("airspeed")
    pfd.airspeed = airspeed
    pfd.airspeed2 = airspeed - 12.34 # 让两个不一样方便查看效果
    alt = smooth_update("altitude")
    pfd.alt = alt
    pfd.vspeed = smooth_update("vspeed")
    pfd.battery = smooth_update("battery")
    pfd.alt2 = alt * 0.3048

    # --- 4. 固定参数 (无平滑) ---
    pfd.zoom = current_params["zoom"]
    pfd.skipskid = smooth_update("skipskid")
    pfd.arm = True if current_params["arm"] == 1 else False

    # 提交刷新
    pfd.update()


pfd.show()

timer = QTimer()
timer.timeout.connect(sync_and_refresh)
timer.start(1000 / 60) # 1000ms/60FPS

log.info(f"pfd 启动，耗时  {time.time() - timestart} 秒。")


# 1. 定义一个专门处理输入的子线程
class ConsoleInputThread(QThread):
    update_signal = Signal(str, float)
    exit_signal = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.daemon = True

    def run(self):
        log.info("-" * 50)
        log.info("交互模式已启动 (事件驱动版)。")
        log.info("输入 'roll 30' 即可立即刷新界面。输入 'exit' 退出程序")
        log.info("-" * 50)

        while True:
            if self.isInterruptionRequested():
                break
            try:
                user_input = input("CMD> ")

                if user_input.strip() == "":
                    continue

                if user_input.strip().lower() == "exit":
                    self.exit_signal.emit()
                    break

                parts = user_input.split()
                if len(parts) == 2:
                    cmd = parts[0].lower()
                    val = float(parts[1])
                    # 发送信号，这会触发主线程的槽函数
                    self.update_signal.emit(cmd, val)
                else:
                    log.err("格式错误: roll 20")

            except ValueError:
                log.err("请输入有效数字")
            except EOFError:
                break
            except Exception as e:
                log.err(f"错误: {e}")

        log.note("Console 线程退出")


# 处理命令并立即触发刷新
# 这个函数运行在主线程中（因为它是 Qt 槽），所以可以安全操作 UI
def handle_command_and_refresh(cmd, val):
    global current_params

    try:
        current_params[cmd] = val
        log.info(f"Set {cmd} to {val}")
    except KeyError:
        log.err(f"未知参数命令: {cmd}")
    except Exception as e:
        log.err(f"刷新时发生错误: {e}")


# 启动输入子线程
input_thread = ConsoleInputThread()
input_thread.update_signal.connect(handle_command_and_refresh)
input_thread.exit_signal.connect(app.quit) # 连接到应用程序的退出槽
input_thread.start()

log.info(f"更新pfd线程启动，耗时  {time.time() - timestart} 秒。")


def kill_input_thread():
    if input_thread.isRunning():
        log.note("正在强制终止输入线程...")
        input_thread.terminate()
        input_thread.wait()
        log.note("输入线程已清理。")


# 将 pfd 的关闭信号连接到这个强杀函数
pfd.view_closed.connect(kill_input_thread)

# 启动程序
sys.exit(app.exec())
