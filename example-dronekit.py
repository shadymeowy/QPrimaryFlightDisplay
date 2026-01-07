import sys
import math
from random import uniform

from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *

from QPrimaryFlightDisplay import QPrimaryFlightDisplay

app = QApplication(sys.argv)
pfd = QPrimaryFlightDisplay()
pfd.zoom = 1

# 模拟参数（缓慢变化）
time_step = 0      # 用于生成平滑变化的全局时间变量
roll_angle = 0
pitch_angle = 0
heading_angle = 0
airspeed_val = 10
alt_val = 0
vspeed_val = 0
battery_level = 50

# 移除真实连接，改为模拟数据生成
# vehicle = connect("udp:127.0.0.1:14551", wait_ready=True)


def update():
    global time_step, roll_angle, pitch_angle, heading_angle, airspeed_val, alt_val, vspeed_val, battery_level

    # 生成平滑变化的模拟数据（使用正弦函数和随机偏移）
    time_step += 0.01 # 缓慢变化的时间步长

    # 1. 生成缓慢波动的roll/pitch/heading（使用低频正弦）
    # roll: ±30度，周期0.4秒（与pitch 0.5秒、heading 0.6秒互质）
    roll_angle = math.sin(time_step * 0.4) * 0.1                
    
    # pitch: ±20度，周期0.5秒（与roll 0.4秒、heading 0.6秒互质）
    pitch_angle = math.sin(time_step * 0.5) * 0.1
                
    # heading: -90~+90度，周期0.6秒（与roll 0.4秒、pitch 0.5秒互质）
    heading_angle = math.sin(time_step * 0.6) * 0.1 

    # 2. 生成缓慢变化的airspeed（10-20 m/s）
    airspeed_val += (uniform(-0.1, 0.1) + 0.05) # 趋势缓慢增加
    airspeed_val = max(10, min(20, airspeed_val))

    # 3. 生成缓慢变化的altitude（0-100m）
    alt_val += (uniform(-0.05, 0.05) + 0.02) # 趋势缓慢上升
    alt_val = max(0, min(100, alt_val))

    # 4. 生成vspeed（-2到+2 m/s）
    vspeed_val = math.sin(time_step * 0.8) * 2

    # 5. 电池电量（20-100%）
    battery_level = (math.sin(time_step * 0.2) * 20 + 60) # 60%为中心波动

    # 更新PFD显示
    pfd.roll = roll_angle
    pfd.pitch = pitch_angle
    pfd.heading = heading_angle
    pfd.airspeed = airspeed_val
    pfd.alt = alt_val
    pfd.vspeed = vspeed_val
    pfd.skipskid = 0
    pfd.arm = True # 模拟已连接状态
    pfd.battery = battery_level

    pfd.update()


timer = QTimer()
timer.timeout.connect(update)
timer.start(1000 / 60)

pfd.show()
try:
    sys.exit(app.exec())
except AttributeError:
    sys.exit(app.exec_())
