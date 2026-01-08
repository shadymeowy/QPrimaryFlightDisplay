# coding = utf-8
# Arch   = manyArch
#
# @File name:       example-dronekit.py
# @brief:           目前准备作为启动pfd的主程序
# @attention:
# @Author:          wyb, 原作者
# @History:         2026-01-08		Create
# @TODO:            将timer不要了, 改为收到信号后更新

import sys
from utils import *
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer, QThread, Signal
from QPrimaryFlightDisplay import QPrimaryFlightDisplay

# 主程序逻辑
app = QApplication(sys.argv)
pfd = QPrimaryFlightDisplay()

# 全局参数初始化
current_params = PrefixDict(roll=0.0, pitch=0.0, heading=0.0, airspeed=10.0, altitude=0.0, vspeed=0.0, battery=50.0, zoom=1, arm=1)


# --- 定时刷新函数：只负责将数据画到屏幕上 ---
def update_display():

    pfd.roll = current_params["roll"]         # rad
    pfd.pitch = current_params["pitch"]       # rad
    pfd.heading = current_params["heading"]   # deg
    pfd.airspeed = current_params["airspeed"] # 无单位
    pfd.alt = current_params["altitude"]      # 无单位
    pfd.vspeed = current_params["vspeed"]
    pfd.battery = current_params["battery"]   # 百分比数值，0~100，但是其他情况也支持

    # 固定参数
    pfd.zoom = current_params["zoom"]
    pfd.skipskid = 0
    pfd.arm = True if current_params["arm"] == 1 else False

    pfd.update()


# 设置定时器
timer = QTimer()
timer.timeout.connect(update_display)
timer.start(1000 // 60) # 间隔1000ms//60FPS

pfd.show()

# ---------------------------------------------------------
# 1. 定义一个专门处理输入的子线程
# ---------------------------------------------------------
from PySide6.QtCore import QThread, Signal


class ConsoleInputThread(QThread):
    update_signal = Signal(str, float)
    exit_signal = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # 【关键点1】设置为守护线程
        # 意味着：当主程序（GUI）退出时，这个线程会被操作系统强制杀死，
        # 不管它是不是卡在 input() 上。
        self.daemon = True # PySide6/Python中通常有效，但在Qt某些版本推荐在start前设置

    def run(self):
        print("-" * 50)
        print("交互模式已启动。输入 'exit' 退出程序")
        print("-" * 50)

        while True:
            # 这里的检查只能在用户输入了东西之后才会触发
            if self.isInterruptionRequested():
                break

            try:
                # 阻塞在这里...
                user_input = input("CMD> ")

                if user_input.strip() == "":
                    continue

                if user_input.strip().lower() == "exit":
                    self.exit_signal.emit() # 通知主程关闭
                    break

                parts = user_input.split()
                if len(parts) == 2:
                    cmd = parts[0].lower()
                    val = float(parts[1])
                    self.update_signal.emit(cmd, val)
                else:
                    print("格式错误: roll 20")

            except ValueError:
                print("请输入有效数字")
            except EOFError:
                break
            except Exception as e:
                print(f"错误: {e}")

        print("Console 线程退出")


# --- 槽函数：处理来自子线程的命令 ---
def handle_command(cmd, val):
    global current_params

    # 根据命令更新对应的参数
    try:
        print(f"当前 {cmd} 设定: {current_params[cmd]}")
        current_params[cmd] = val
        print(f"Set {cmd} to {val}")
    except:
        print(f"未知命令: {cmd}")


# 启动输入子线程
input_thread = ConsoleInputThread()
input_thread.update_signal.connect(handle_command)
input_thread.exit_signal.connect(app.quit) # 连接到应用程序的退出槽
input_thread.start()


def kill_input_thread():
    if input_thread.isRunning():
        print("正在强制终止输入线程...")
        input_thread.terminate()
        input_thread.wait()
        print("输入线程已清理。")


# 将 pfd 的关闭信号连接到这个强杀函数
pfd.view_closed.connect(kill_input_thread)

# 启动程序
sys.exit(app.exec())
