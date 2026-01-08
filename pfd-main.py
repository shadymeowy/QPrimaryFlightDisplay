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
from PySide6.QtCore import QThread, Signal
from QPrimaryFlightDisplay import QPrimaryFlightDisplay
import time

log.info("环境载入完成，开始初始化。")
timestart = time.time()

# 主程序逻辑
app = QApplication(sys.argv)
pfd = QPrimaryFlightDisplay()

# 全局参数初始化
current_params = PrefixDict(roll=0.0, pitch=0.0, heading=0.0, airspeed=10.0, altitude=0.0, vspeed=0.0, battery=50.0, zoom=1, arm=1)

log.info(f"全局初始化完成，耗时  {time.time() - timestart} 秒。")


def sync_and_refresh():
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


pfd.show()
sync_and_refresh()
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
        sync_and_refresh()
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
