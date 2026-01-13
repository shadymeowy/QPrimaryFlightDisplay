import os
import sys

from math import cos, radians, tan, pi, sin, sqrt, degrees, fabs

from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtOpenGL import *
from PySide6.QtOpenGLWidgets import *

if "NO_GL" in os.environ and os.environ["NO_GL"] == "1":
    print("NO_GL is set, using QWidget instead of QOpenGLWidget", file=sys.stderr)
    WidgetClass = QWidget
else:
    WidgetClass = QOpenGLWidget


class QPrimaryFlightDisplay(WidgetClass):
    view_closed = Signal()

    def closeEvent(self, event):
        self.view_closed.emit()
        super().closeEvent(event)

    def __init__(self, zoom=0.5, parent=None):
        super().__init__(parent)
        self.ais_mask_on = True
        self.roll = 0
        self.pitch = 0
        self.heading = 0
        self.skipskid = 0
        self.airspeed = 0
        self.airspeed2 = 0
        self.alt = 0
        self.alt2 = 0
        self.vspeed = 0
        self.trunrate = 0
        self.airspeedtrend = 0

        self.zoom = zoom
        self.setMinimumSize(int(900 * self.zoom), int(700 * self.zoom))
        self.resize(int(900 * self.zoom), int(700 * self.zoom))
        self.setWindowTitle("PFD")

        self.sethdg = 0
        self.setairspeed = 0
        self.setalt = 0

        self.fd_on = True
        self.fdx = 0
        self.fdy = 0

        self.trk_on = True
        self.trkhdg = 0
        self.trkpitch = 0

        self.ls_on = True
        self.loc = 0
        self.gs = 0

        self.target_on = True
        self.targethdg = 0
        self.targetpitch = 0

        self.ground_alt = 0
        self.ground_alt_green = 100
        self.ground_alt_amber = 50
        self.ground_alt_red = 20

        # 安全值(警报值, 红色)
        self.max_airspeed = 320
        self.min_airspeed = 40
        self.max_alt = 1640
        self.min_alt = 30
        self.max_vs = 2500
        self.min_vs = -2500

        # 警告值, 琥珀色
        self.p_max_airspeed = 300
        self.p_min_airspeed = 60
        self.p_max_alt = 400
        self.p_min_alt = 90
        self.p_max_vs = 1500
        self.p_min_vs = -1500

        self.sf_airspeed = 140

        self.text_northwest = "NWTEXT"
        self.text_northeast = "NETEXT"
        self.ais_amber_alarm = ""
        self.ais_red_alert = ""

        self.redalert = "",
        self.amberalarm = "",

        self.blink_obj_on = True # 控制闪烁控件当前是否亮，这个应该由timer触发

        if WidgetClass == QOpenGLWidget:
            self.setAutoFillBackground(False)
            fmt = QSurfaceFormat()
            fmt.setSamples(8)
            self.setFormat(fmt)
        QApplication.instance().paletteChanged.connect(self.update_style)
        self.update_style()

    def update_style(self, palette=None):
        # 如果未传入palette参数，使用当前组件的默认调色板
        palette = palette or self.palette()

        # 获取当前设备的DPI，并计算缩放比例
        self.dpi = min(self.logicalDpiX(), self.logicalDpiY())
        self.scale = (self.dpi / 96) * self.zoom

        # 定义缩放因子
        z = self.zoom
        s = self.scale

        self.transparent = QColor(0, 0, 0, 0)

        # 设置前景色（WindowText）和不同宽度的画笔
        self.fg = QColor("#efefef")
        self.fg2 = QPen(self.fg, 2 * s)
        self.fg3 = QPen(self.fg, 3 * s)
        self.fg3.setCapStyle(Qt.RoundCap)

        # 设置高亮色（Highlight）及其画笔
        self.hg = QColor("#ffe000")
        self.hg2 = QPen(self.hg, 2 * s)
        self.hg2.setJoinStyle(Qt.RoundJoin)
        self.hg2.setCapStyle(Qt.RoundCap)
        self.hg4 = QPen(self.hg, 4 * s)
        self.hg4.setJoinStyle(Qt.RoundJoin)
        self.hg4.setCapStyle(Qt.RoundCap)
        self.hg8 = QPen(self.hg, 8 * s)
        self.hg8.setJoinStyle(Qt.RoundJoin)
        self.hg8.setCapStyle(Qt.RoundCap)

        # 设置基础色（Base）和警告、错误、提示颜色
        self.bsbr = QColor("#1e1e1e")
        self.wrn = QColor("#f67400") # 琥珀色
        self.amber = self.wrn        # 琥珀色
        self.wrn3 = QPen(self.wrn, 3 * s)
        self.wrn3.setJoinStyle(Qt.RoundJoin)
        self.wrn3.setCapStyle(Qt.RoundCap)
        self.err = QColor("#aa1100") # 红色
        self.red = self.err          # 红色
        self.err3 = QPen(self.err, 3 * s)
        self.err3.setJoinStyle(Qt.RoundJoin)
        self.err3.setCapStyle(Qt.RoundCap)
        self.pst = QColor("#47c852") # 绿色
        self.green = self.pst        # 绿色
        self.green3 = QPen(self.green, 3 * s)

        # 设置特殊颜色
        self.sky = QColor("#00a3bc")
        self.ground = QColor("#a38d51")
        self.yellow = QColor("#ffeb00")
        self.yellow3 = QPen(self.yellow, 3 * s)
        self.gray = QColor("#606060")
        self.black = QColor("#000000")
        self.blue = QColor("#04baf4")
        self.blue3 = QPen(self.blue, 3 * s)
        self.pink = QColor("#f60086")
        self.pink3 = QPen(self.pink, 3 * s)

        # 设置不同字号的字体
        self.font10 = QFont("Arial", 10 * z)
        self.font12 = QFont("Arial", 12 * z)
        self.font14 = QFont("Arial", 14 * z)
        self.font16 = QFont("Arial", 16 * z)
        self.font18 = QFont("Arial", 18 * z)
        self.font20 = QFont('Arial', 20 * z)
        self.font22 = QFont('Arial', 22 * z)
        self.font24 = QFont('Arial', 24 * z)
        self.font26 = QFont('Arial', 26 * z)

    def paintEvent(self, e):
        dpi = min(self.logicalDpiX(), self.logicalDpiY())      # 获取当前设备的DPI，取X和Y方向的较小值
        if dpi != self.dpi:                                    # 如果DPI发生变化
            self.update_style()                                # 更新样式
        self.painter = QPainter()                              # 创建QPainter对象
        self.painter.begin(self)                               # 开始绘制到当前组件
        self.painter.setRenderHints(QPainter.Antialiasing)     # 启用抗锯齿
        self.painter.setRenderHints(QPainter.TextAntialiasing) # 启用文本抗锯齿
        self.painter.setPen(self.fg)                           # 设置画笔颜色
        self.painter.setFont(self.font16)                      # 设置字体

        # 按顺序依次覆盖图层
        self.draw_region()         # 地面区域
        self.draw_region(sky=True) # 天空区域
        self.draw_markers()        # AIS俯仰刻度线
        self.draw_fd()             # fd指引
        self.draw_cursor()         # 飞机符号
        self.draw_rounded_mask()   # AIS遮罩
        self.draw_skipskid()       # 坡度指示器和侧滑仪
        self.draw_heading()        # 航向
        self.draw_airspeed()       # 空速
        self.draw_vspeed()         # 垂直速度
        self.draw_altimeter()      # 高度计
        self.draw_status()         # 左右下角状态信息
        self.draw_ils()            # ILS
        self.draw_trk()            # trk小鸟
        self.draw_text_above()     # 左右上角的文本
        self.draw_AIS_alarm_text() # AIS中央警报文字
        self.draw_target()         # 目标位置
        self.painter.end()

    # 绘制AIS圆角矩形外部遮罩
    def draw_rounded_mask(self):
        if self.ais_mask_on:
            s = self.scale
            painter = self.painter
            painter.save()
            painter.resetTransform()

            w = self.width()
            h = self.height()

            x1 = w / 16 + 170 * s
            y1 = 150 * s
            x2 = 15 * w / 16 - 170 * s
            y2 = h - 150 * s

            # 计算中间圆角矩形的宽和高
            rect_w = x2 - x1
            rect_h = y2 - y1

            # 圆角半径在这里设置 (单位: 像素)
            radius = 20

            path = QPainterPath()
            path.addRect(0, 0, w, h)
            path.addRoundedRect(x1, y1, rect_w, rect_h, radius, radius)
            path.setFillRule(Qt.FillRule.OddEvenFill)
            bg_color = self.bsbr
            painter.setPen(Qt.PenStyle.NoPen) # 无边框
            painter.setBrush(bg_color)
            painter.drawPath(path)
            painter.restore()

    # 左右下角状态信息
    def draw_status(self):
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        painter = self.painter

        if self.redalert == "":
            painter.setBrush(self.bsbr)
        else:
            painter.setBrush(self.red)
        painter.setPen(self.fg)
        painter.setFont(self.font20)
        rect = QRectF(w - 250 * s, h - 50 * s, 250 * s, 50 * s)
        painter.drawRect(rect)
        painter.drawText(rect, Qt.AlignCenter, f"{self.redalert}")

        if self.amberalarm == "":
            painter.setBrush(self.bsbr)
        else:
            painter.setBrush(self.amber)
        rect = QRectF(0, h - 50 * s, 250 * s, 50 * s)
        painter.drawRect(rect)
        painter.drawText(rect, Qt.AlignCenter, f"{self.amberalarm}")

    # 垂直速度
    def draw_vspeed(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale                     # 所有额外的,针对绝对坐标的偏移都应该包含该偏移系数,这是和屏幕缩放倍数相关的
        v = self.vspeed                    # 垂直速度
        x2 = 15 * w / 16 + 35 * s          # 右侧x边界
        x1 = 15 * w / 16 - 50 * s + 23 * s # 左侧x边界
        y1 = h / 15 + 30 * s
        y2 = h - y1                        # 最下的y边界
        yc = h / 2
        chamfer = (y2 - y1) * 0.15         # 切角高度占比

        # 矩形背景
        bg_points = QPolygonF([
            QPointF(x2, y1 + chamfer), # 右上(切角处)
            QPointF(x2, y2 - chamfer), # 右下(切角处)
            QPointF(x1, y2),           # 左下
            QPointF(x1, y1)            # 左上
        ])

        painter.save()
        painter.setPen(self.fg)
        painter.setBrush(self.gray)
        painter.drawPolygon(bg_points)
        painter.restore()

        max_h = yc - y1 # 单侧最大高度像素

        # 分段映射
        def get_y_pos(val):
            abs_val = abs(val)
            sign = -1 if val > 0 else 1
            pct = 0.0
            if abs_val <= 600:
                pct = abs_val / 600.0 * 0.35
            elif abs_val <= 1200:
                pct = 0.35 + (abs_val - 600) / 600.0 * 0.2
            elif abs_val <= 1800:
                pct = 0.55 + (abs_val - 1200) / 600.0 * 0.15
            elif abs_val <= 2400:
                pct = 0.70 + (abs_val - 1800) / 600.0 * 0.15
            elif abs_val <= 3000:
                pct = 0.85 + (abs_val - 2400) / 600.0 * 0.15
            else:
                pct = 1.0
            return yc + (pct * max_h * sign)

        # --- 4. 绘制刻度线 ---
        painter.save()
        painter.setPen(QPen(self.fg, 2 * s))
        painter.drawLine(QPointF(x1, yc), QPointF(x1 + 30 * s, yc)) # 绘制中心线

        # 定义刻度列表, ft/min, 长度
        ticks = [(600, 2), (1200, 2), (1800, 2), (2400, 2)]

        for val, len_factor in ticks:
            for sign in [1, -1]: # 上下对称绘制
                curr_v = val * sign
                y_pos = get_y_pos(curr_v)
                if y_pos < y1 or y_pos > y2: continue
                tick_len = 12 * s * len_factor
                painter.drawLine(QPointF(x1, y_pos), QPointF(x1 + tick_len, y_pos))

        # 保护区域线
        if self.blink_obj_on:
            if v > self.max_vs or v < self.min_vs:
                color = self.red
            elif v > self.p_max_vs or v < self.p_min_vs:
                color = self.amber
            else:
                color = self.green
        else:
            color = self.green
        painter.setPen(QPen(color, 2 * s))
        y_pos = get_y_pos(self.p_max_vs)
        tick_len = 12 * s
        painter.drawLine(QPointF(x1, y_pos), QPointF(x1 + tick_len, y_pos))
        painter.drawLine(QPointF(x1, y_pos + 3 * s), QPointF(x1 + tick_len, y_pos + 3 * s))
        y_pos = get_y_pos(-self.p_max_vs)
        tick_len = 12 * s
        painter.drawLine(QPointF(x1, y_pos), QPointF(x1 + tick_len, y_pos))
        painter.drawLine(QPointF(x1, y_pos - 3 * s), QPointF(x1 + tick_len, y_pos - 3 * s))

        painter.restore()

        tip_y = get_y_pos(v)
        tip_y = max(min(y2, tip_y), y1)

        def vsline(color):
            painter.save()
            pen = QPen(color, 5 * s)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.drawLine(QPointF(x1, tip_y), QPointF(w, yc)) # 搞到屏幕边缘
            painter.restore()

        # 指针和文本
        av = abs(v)
        if av < self.p_max_vs: # 处理报警
            color = self.green
        elif av < self.max_vs:
            color = self.amber
        else:
            color = self.red

        if abs(v) > 3000: # 处理范围
            if self.blink_obj_on:
                vsline(color)
            else:
                vsline(self.green)
        else:
            vsline(color)

        # 文本
        if abs(v) > 100:                            # 太小了就不给字了
            box_x_left = x2 - 40 * s
            box_x_right = x2 - 5 * s
            box_y_top = tip_y - 15 * s
            box_y_bottom = tip_y + 15 * s
            box_w = box_x_right - box_x_left
            box_h = box_y_bottom - box_y_top
            painter.save()
            painter.setBrush(self.black)            # 背景刷
            painter.setPen(self.yellow3)            # 边框色
            painter.drawPolygon([
                QPointF(box_x_right, box_y_bottom),
                QPointF(box_x_right, box_y_top),
                QPointF(box_x_left, box_y_top),
                QPointF(box_x_left, box_y_bottom),
            ])
            painter.setFont(self.font14)
            painter.setPen(self.fg)
            text_rect = QRectF(box_x_left, box_y_top, box_w, box_h)
            painter.drawText(text_rect, Qt.AlignCenter, f"{abs(v)/100:.0f}")
            painter.restore()

    # 速度高度的保护带风格: 条纹
    def draw_pfd_stripes(self, painter, xl, xr, y_start, y_end, r, ratio, islineleft, color, bsbr):
        if r <= 0:
            return
        painter.save()
        painter.setPen(color)
        painter.setBrush(bsbr)
        width = xr - xl
        block_height = r * ratio
        current_y = y_start
        if y_start < y_end: # 警告条向下
            while current_y < y_end:
                draw_h = min(block_height, y_end - current_y)
                if draw_h > 0:
                    painter.drawRect(QRectF(xl, current_y, width, draw_h))
                current_y += r
        else:               # 警告条向上
            while current_y > y_end:
                draw_h = max(block_height, y_end - current_y)
                if draw_h > 0:
                    painter.drawRect(QRectF(xl, current_y, width, draw_h))
                current_y -= r
        pen = painter.pen()
        pen.setWidth(3 * self.scale)
        painter.setPen(pen)
        if y_start > y_end:
            jiaozhun = +4 * self.scale
        else:
            jiaozhun = +self.scale

        if islineleft == True:
            painter.drawLine(QPointF(xl, y_start + jiaozhun), QPointF(xl, y_end))
        else:
            painter.drawLine(QPointF(xr, y_start + jiaozhun), QPointF(xr, y_end))
        painter.restore()

    # 速度高度的保护带风格: 实心
    def draw_pfd_alertband(self, painter, xl, xr, y_start, y_end, r, color):
        if r <= 0:
            return
        painter.save()
        painter.setPen(color)
        painter.setBrush(color)
        painter.drawRect(QRectF(xl, y_start, xr - xl, y_end - y_start))
        painter.restore()

    # 高度计
    def draw_altimeter(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        v = self.alt
        per = 70 * s  # 大刻度长度
        inc = 15      # 大刻度高度数值差
        r = per / inc # 单位高度对应的像素
        x2 = 15 * w / 16 - 35 * s
        x1 = x2 - 90 * s
        y1 = h / 15 + 20 * s
        y2 = h - y1
        yc = (y1 + y2) / 2

        painter.setFont(self.font14)
        self.bsbr.setAlpha(128)
        painter.setBrush(self.bsbr)
        self.bsbr.setAlpha(255)
        painter.setPen(self.fg)
        painter.setBrush(self.gray)
        painter.drawRect(x1, y1, x2 - x1 - 10 * s, y2 - y1)
        painter.setBrush(self.bsbr)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(x1, y1, x1, y2))
        painter.save()
        painter.setClipRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        l1 = int((yc + v * r - y2) / per) - 1
        l2 = int((yc + v * r - y1) / per) + 1
        for i in range(l1, l2 + 1):
            pos = -i * per + v * r
            if (i % 2) == 0:
                painter.drawLine(QLineF(x1, yc + pos, x1 + 20 * s, yc + pos))
                painter.drawText(QRectF(x1 + 22 * s, yc + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignLeft, str(i * inc))
            else:
                painter.drawLine(QLineF(x1, yc + pos, x1 + 15 * s, yc + pos))
                painter.drawText(QRectF(x1 + 23 * s, yc + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignLeft, str(i * inc))
            for j in range(-5, 6):
                painter.drawLine(QLineF(x1, yc + pos + j / 5 * per, x1 + 8 * s, yc + pos + j / 5 * per))
        painter.restore()
        painter.setBrush(self.bsbr)
        painter.setBrush(self.black)

        # 无线电高度
        if self.ground_alt <= self.ground_alt_green * 2:
            if self.ground_alt > self.ground_alt_amber:
                painter.setPen(self.green)
            elif self.ground_alt > self.ground_alt_red:
                painter.setPen(self.amber)
            else:
                painter.setPen(self.red)
            painter.setFont(self.font26)
            ground_alt_x = 0.7 * w / 2
            ground_alt_y = 1.1 * h / 2
            painter.drawText(QRectF(ground_alt_x, ground_alt_y, 300 * s, 50 * s), Qt.AlignVCenter | Qt.AlignLeft, f"{self.ground_alt:5.0f}")
        painter.setPen(self.fg3)
        painter.setFont(self.font14)

        # 琥珀色高度
        pymax = yc - (self.p_max_alt - v) * r
        if pymax > y1:
            if pymax > y2: pymax = y2
            self.draw_pfd_stripes(painter, x1 - 7 * s, x1, pymax, y1, 2 * r, 0.5, True, self.amber, self.amber)

        pymin = yc - (self.p_min_alt - v) * r
        if pymin < y2:
            if pymin < y1: pymin = y1
            self.draw_pfd_stripes(painter, x1 - 7 * s, x1, pymin, y2, 2 * r, 0.5, True, self.amber, self.amber)

        # 红色高度
        ymax = yc - (self.max_alt - v) * r
        if ymax > y1:
            if ymax > y2: ymax = y2
            self.draw_pfd_alertband(painter, x1 - 10 * s, x1, ymax, y1, 2 * r, self.red)

        ymin = yc - (self.min_alt - v) * r
        if ymin < y2:
            if ymin < y1: ymin = y1
            self.draw_pfd_alertband(painter, x1 - 10 * s, x1, ymin, y2, 2 * r, self.red)

        # 设定高度游标
        painter.setPen(self.blue3)
        painter.setBrush(self.blue)
        yset = yc - (self.setalt - v) * r
        if yset < y2 and yset > y1:
            painter.drawPolygon([
                QPointF(x1, yset + 25 * s),
                QPointF(x1, yset - 25 * s),
                QPointF(x1 + 15 * s, yset - 25 * s),
                QPointF(x1, yset),
                QPointF(x1 + 15 * s, yset + 25 * s),
            ])

        # 设定 单位高度框, 次要
        painter.setFont(self.font12)
        painter.setBrush(self.black)
        painter.drawPolygon([
            QPointF(x2 + 15 * s, yc - 55 * s),
            QPointF(x2 + 15 * s, yc - 25 * s),
            QPointF(x1 + 40 * s, yc - 25 * s),
            QPointF(x1 + 40 * s, yc - 55 * s),
        ])
        painter.setPen(self.fg3)
        painter.drawText(QRectF(x1 + 25 * s, yc - 65 * s, x2 - 13 * s - x1, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.setalt, 1)))

        # 米 单位高度框, 次要
        painter.drawPolygon([
            QPointF(x2 + 15 * s, yc + 55 * s),
            QPointF(x2 + 15 * s, yc + 25 * s),
            QPointF(x1 + 40 * s, yc + 25 * s),
            QPointF(x1 + 40 * s, yc + 55 * s),
        ])
        painter.drawText(QRectF(x1 + 25 * s, yc + 15 * s, x2 - 13 * s - x1, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.alt2, 1)))

        # 英尺框(主要)
        def inchmainframe(color):
            painter.save()
            yellow_pen = QPen(color)
            yellow_pen.setWidthF(5 * s)
            painter.setPen(yellow_pen)
            painter.setBrush(self.black)
            painter.drawPolygon([
                QPointF(x2 + 15 * s, yc - 25 * s),
                QPointF(x2 + 15 * s, yc + 25 * s),
                QPointF(x1 + 33 * s, yc + 25 * s),
                QPointF(x1, yc),
                QPointF(x1 + 33 * s, yc - 25 * s),
            ])
            painter.restore()

        if self.blink_obj_on:
            if v > self.max_alt or v < self.min_alt:
                color = self.red
            elif v > self.p_max_alt or v < self.p_min_alt:
                color = self.amber
            else:
                color = self.yellow
        else:
            color = self.yellow
        inchmainframe(color)

        painter.setFont(self.font18)
        painter.drawText(QRectF(x1 + 25 * s, yc - 25 * s, x2 - 17 * s - x1, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(v)))

    # 空速
    def draw_airspeed(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        v = self.airspeed
        per = 40 * s
        inc = 5    # 刻度间隔

        r = per / inc # 一个刻度的长度
        x1 = w / 16 + 35 * s
        x2 = x1 + 90 * s
        y1 = h / 15 + 20 * s
        y2 = h - y1
        yc = (y1 + y2) / 2

        self.bsbr.setAlpha(255)
        painter.setPen(self.fg)
        painter.setBrush(self.gray)
        painter.drawRect(x1 + 10 * s, y1, x2 - x1 - 10 * s, y2 - y1)
        painter.setBrush(self.bsbr)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(x2, y1, x2, y2))
        painter.save()
        painter.setClipRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        l1 = int((yc + v * r - y2) / per) - 1
        l2 = int((yc + v * r - y1) / per) + 1
        for i in range(l1, l2 + 1):
            pos = -i * per + v * r
            if (i % 2) == 0: # 大数字
                painter.drawLine(QLineF(x2, yc + pos, x2 - 25 * s, yc + pos))
                painter.drawText(QRectF(x1, yc + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignRight, str(i * inc))
            else:            # 短刻度线
                painter.drawLine(QLineF(x2, yc + pos, x2 - 15 * s, yc + pos))

        # 速度提示双等号绿色线
        sfv = -(self.sf_airspeed - v) * r + yc
        if sfv > y1 and sfv < y2:
            painter.setPen(self.green)
            painter.drawLine(QLineF(x2, sfv + 6 * s, x2 - 24 * s, sfv + 6 * s))
            painter.drawLine(QLineF(x2, sfv - 6 * s, x2 - 24 * s, sfv - 6 * s))

        painter.restore()
        painter.setBrush(self.black)

        # 琥珀色速度
        pymax = yc - (self.p_max_airspeed - v) * r
        if pymax > y1:
            if pymax > y2: pymax = y2
            self.draw_pfd_stripes(painter, x2, x2 + 7 * s, pymax, y1, 2 * r, 0.5, False, self.amber, self.amber)

        pymin = yc - (self.p_min_airspeed - v) * r
        if pymin < y2:
            if pymin < y1: pymin = y1
            self.draw_pfd_stripes(painter, x2, x2 + 7 * s, pymin, y2, 2 * r, 0.5, False, self.amber, self.amber)

        # 红色速度
        ymax = yc - (self.max_airspeed - v) * r
        if ymax > y1:
            if ymax > y2: ymax = y2
            self.draw_pfd_alertband(painter, x2 + 10 * s, x2, ymax, y1, 2 * r, self.red)

        ymin = yc - (self.min_airspeed - v) * r
        if ymin < y2:
            if ymin < y1: ymin = y1
            self.draw_pfd_alertband(painter, x2 + 10 * s, x2, ymin, y2, 2 * r, self.red)

        # 设定速度游标
        painter.setPen(self.blue3)
        painter.setBrush(self.blue)
        yset = yc - (self.setairspeed - v) * r
        if yset < y2 and yset > y1:
            painter.drawPolygon([
                QPointF(x2, yset + 25 * s),
                QPointF(x2, yset - 25 * s),
                QPointF(x2 - 15 * s, yset - 25 * s),
                QPointF(x2, yset),
                QPointF(x2 - 15 * s, yset + 25 * s),
            ])

        # 设定速度文本
        painter.setBrush(self.black)
        painter.drawPolygon([
            QPointF(x1 - 20, yc - 25 * s),
            QPointF(x1 - 20, yc - 55 * s),
            QPointF(x2 - 33 * s, yc - 55 * s),
            QPointF(x2 - 33 * s, yc - 25 * s),
        ])
        painter.setPen(self.fg3)
        painter.setFont(self.font12)
        painter.drawText(QRectF(x1 - 27, yc - 65 * s, x2 - 33 * s - x1 + 15, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.setairspeed, 2)))

        # 第二速度(一般是地速或者GPS速度)
        painter.drawPolygon([
            QPointF(x1 - 20, yc + 25 * s),
            QPointF(x1 - 20, yc + 55 * s),
            QPointF(x2 - 33 * s, yc + 55 * s),
            QPointF(x2 - 33 * s, yc + 25 * s),
        ])
        painter.setBrush(self.bsbr)

        painter.setFont(self.font12)
        painter.drawText(QRectF(x1 - 27, yc + 15 * s, x2 - 33 * s - x1 + 15, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.airspeed2, 2)))

        # 空速(主要)
        def airspeedmainframe(color):
            painter.save()
            yellow_pen = QPen(color)
            yellow_pen.setWidthF(5 * s)
            painter.setPen(yellow_pen)
            painter.setBrush(self.black)
            painter.drawPolygon([
                QPointF(x1 - 15, yc - 25 * s),
                QPointF(x1 - 15, yc + 25 * s),
                QPointF(x2 - 33 * s, yc + 25 * s),
                QPointF(x2, yc),
                QPointF(x2 - 33 * s, yc - 25 * s),
            ])
            painter.restore()

        if self.blink_obj_on:
            if v > self.max_airspeed or v < self.min_airspeed:
                color = self.red
            elif v > self.p_max_airspeed or v < self.p_min_airspeed:
                color = self.amber
            else:
                color = self.yellow
        else:
            color = self.yellow
        airspeedmainframe(color)

        painter.setBrush(self.bsbr)
        painter.setFont(self.font20)
        painter.drawText(QRectF(x1 - 25, yc - 25 * s, x2 - 33 * s - x1 + 20, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(v)))

        # 速度趋势
        pen = QPen(self.yellow)
        pen.setWidth(7.5 * s)
        painter.setPen(pen)
        painter.setBrush(self.yellow)
        painter.drawLine(QLineF(x2 - 3.75 * s, yc, x2 - 3.75 * s, yc - self.airspeedtrend * r)) # TODO

    # 航向表
    def draw_heading(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        if self.heading is None:
            return
        hd = -radians(self.heading)
        hdg = self.heading
        tr = -radians(self.trkhdg) - hd
        trk = self.trkhdg
        sethd = -radians(self.sethdg) - hd
        sethdg = self.sethdg
        targethd = -radians(self.targethdg) - hd
        targethdg = self.targethdg
        hdg = hdg % 360
        trk = trk % 360
        sethdg = sethdg % 360
        targethdg = targethdg % 360
        if hdg == 0: hdg = 360
        if trk == 0: trk = 360
        if sethdg == 0: sethdg = 360
        if targethdg == 0: targethdg = 360
        tr = (tr + pi) % (2 * pi) - pi
        sethd = (sethd + pi) % (2 * pi) - pi
        targethd = (targethd + pi) % (2 * pi) - pi

        x = min(4 * w / 16, 4 * h / 16)
        cx = w / 2
        cy = 17 * h / 16

        # 罗盘背景
        painter.resetTransform()
        painter.setPen(self.fg)
        painter.setBrush(self.gray)
        painter.drawEllipse(w / 2 - x, 17 * h / 16 - x, 2 * x, 2 * x)

        for i in range(72):
            trans = QTransform()
            trans.translate(w / 2, 17 * h / 16)
            trans.rotateRadians((i / 72) * 2 * pi + hd)
            painter.setTransform(trans)
            if (i % 2) == 0:
                if ((i // 2) % 3) == 0:
                    t = str(i // 2)
                    if i == 0:
                        t = "N"
                    elif i == 18:
                        t = "E"
                    elif i == 36:
                        t = "S"
                    elif i == 54:
                        t = "W"
                    painter.drawText(QRectF(-20 * s, -x + 10 * s, 40 * s, 40 * s), Qt.AlignCenter | Qt.AlignTop, t)
                    painter.setPen(self.fg3)
                    painter.drawLine(QLineF(0, -x, 0, -x + 15 * s))
                    painter.setPen(self.fg)
                painter.drawLine(QLineF(0, -x, 0, -x + 15 * s))
            elif i == 9 or i == 27 or i == 45 or i == 63:
                painter.setPen(self.fg3)
                painter.drawLine(QLineF(0, -x, 0, -x + 25 * s))
                painter.setPen(self.fg)
            else:
                painter.drawLine(QLineF(0, -x, 0, -x + 7 * s))
            painter.resetTransform()

        def heading_arrow(color, angle, width):
            painter.save()
            trans = QTransform()
            trans.translate(cx, cy)
            trans.rotateRadians(-angle)
            painter.setTransform(trans)
            painter.setBrush(self.black)
            pen = QPen(color)
            pen.setWidthF(5 * s)
            painter.setPen(pen)
            painter.drawLine(QLineF(0, -x, 0, x))
            painter.drawPolygon([QPointF(-width * s, -x + 17 * s), QPointF(0, -x + 2 * s), QPointF(width * s, -x + 17 * s)])
            painter.restore()

        # trk 箭头
        if abs(tr) <= 1.22173: # 70度大概
            heading_arrow(self.green, tr, 9)
        else:                  # 超过70度就闪烁且靠边
            if self.blink_obj_on:
                tr = 1.22173 * tr / abs(tr)
                heading_arrow(self.green, tr, 9)

        # sethdg 箭头
        if abs(sethd) <= 1.22173: # 70度大概
            heading_arrow(self.blue, sethd, 5)
        else:                     # 超过70度就闪烁且靠边
            if self.blink_obj_on:
                sethd = 1.22173 * sethd / abs(sethd)
                heading_arrow(self.blue, sethd, 5)

        if self.target_on:               # 目标箭头 (他没有指数, 因为文本放不下了, 详细放到ND吧)
            if abs(targethd) <= 1.22173: # 70度大概
                heading_arrow(self.pink, targethd, 5)
            else:                        # 超过70度就闪烁且靠边
                if self.blink_obj_on:
                    targethd = 1.22173 * targethd / abs(targethd)
                    heading_arrow(self.pink, targethd, 5)

        # 机头方向HDG的黄色线条
        pen = QPen(self.yellow)
        pen.setWidthF(5 * s)
        painter.setPen(pen)
        hdgx = x
        painter.setBrush(self.black)
        painter.drawLine(QLineF(cx, cy - hdgx - 15 * s, cx, cy - hdgx + 15 * s))
        painter.drawLine(QLineF(cx - 5 * s, cy - hdgx - 10 * s, cx + 5 * s, cy - hdgx - 10 * s))

        # 转弯速度仪
        rect = QRectF(w / 2 - x - 2.5 * s, 17 * h / 16 - x - 2.5 * s, 2 * x + 2.5 * s, 2 * x + 2.5 * s)
        pen = QPen(self.yellow)
        pen.setWidth(5 * s)
        painter.setPen(pen)
        painter.setBrush(self.yellow)
        qt_start_angle = 90 * 16
        qt_span_angle = int(-self.trunrate * 16)
        painter.drawArc(rect, qt_start_angle, qt_span_angle)

        # hdg 字
        text_str = f"{hdg:05.1f}"
        x = w / 2 - 25 * s
        y = h - 60 * s
        fm = painter.fontMetrics()
        text_width = fm.horizontalAdvance(text_str) # 文字宽度
        text_height = fm.height()                   # 文字高度
        text_ascent = fm.ascent()                   # 基线到顶部的距离
        padding = 2
        bg_rect = QRectF(x - 2, y - text_ascent - 2, text_width + 2 * padding, text_height + 2 * padding)
        painter.setPen(self.yellow)
        painter.setBrush(self.black)
        painter.drawRect(bg_rect)
        painter.setPen(self.fg)
        painter.drawText(x, y, text_str)

        # trk 字
        text_str = f"{trk:05.1f}"
        x = w / 2 - 70 * s
        y = h - 20 * s
        fm = painter.fontMetrics()
        text_width = fm.horizontalAdvance(text_str) # 文字宽度
        text_height = fm.height()                   # 文字高度
        text_ascent = fm.ascent()                   # 基线到顶部的距离
        padding = 2
        bg_rect = QRectF(x - 2, y - text_ascent - 2, text_width + 2 * padding, text_height + 2 * padding)
        painter.setPen(self.green)
        painter.setBrush(self.black)
        painter.drawRect(bg_rect)
        painter.setPen(self.fg)
        painter.drawText(x, y, text_str)

        # sethdg 字
        text_str = f"{sethdg:05.1f}"
        x = w / 2 + 20 * s
        y = h - 20 * s
        fm = painter.fontMetrics()
        text_width = fm.horizontalAdvance(text_str) # 文字宽度
        text_height = fm.height()                   # 文字高度
        text_ascent = fm.ascent()                   # 基线到顶部的距离
        padding = 2
        bg_rect = QRectF(x - 2, y - text_ascent - 2, text_width + 2 * padding, text_height + 2 * padding)
        painter.setPen(self.blue)
        painter.setBrush(self.black)
        painter.drawRect(bg_rect)
        painter.setPen(self.fg)
        painter.drawText(x, y, text_str)

    # AIS俯仰刻度线
    def draw_markers(self):
        p = self.pitch
        s = self.scale

        p_pixel = p * (10 * s) * 180 / pi # 基础换算：原代码中 r=50 对应 5度，即 10像素/度
        limit = 450 * s                   # 现在需要80度范围(上下各40度)，即 40 * 10 = 400像素。这里设置为 450 (45度) 以防止边缘突然消失，留出余量。

        # 更密的刻度，为了覆盖90度，循环 1 到 40 (40 * 2.5 = 100度)
        for i in range(1, 40):
            deg = i * 2.5         # 当前刻度的度数
            offset = deg * 10 * s # 计算当前刻度距离中心的像素距离

            # 判断刻度类型
            is_major = (deg % 10 == 0) # 10, 20, 30... (大刻度)
            is_medium = (deg % 5 == 0) # 5, 15, 25...  (中刻度，包含大刻度逻辑，需在下方排除)
            text = ""
            size = 0
            if is_major:               # 10度刻度：长线 + 文字
                size = 40 * s + i * 2
                text = f"  {int(deg)}"
            elif is_medium:            # 5度刻度：中线 + 文字
                size = 40 * s
                text = ""
            else:                      # 2.5度刻度：短线 + 无文字
                size = 20 * s          # 设置一个较短的长度
                text = ""              # 不显示文字

            # 绘制逻辑：判断是否在屏幕可见范围内 (上下限)

            # 天空方向 (Positive Pitch)
            if -limit < p_pixel + offset < limit:
                self.draw_marker(p_pixel + offset, size, text)

            # 地面方向 (Negative Pitch)
            if -limit < p_pixel - offset < limit:
                self.draw_marker(p_pixel - offset, size, text)

    # AIS俯仰刻度线: 绘制单条
    def draw_marker(self, p, r, t=""):
        painter = self.painter
        painter.save()
        w = self.geometry().width()
        h = self.geometry().height()
        b = -self.roll
        s = self.scale
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(w / 2 - p * sin(b) - r * cos(b), h / 2 + p * cos(b) - r * sin(b), w / 2 - p * sin(b) + r * cos(b), h / 2 + p * cos(b) + r * sin(b)))

        trans = QTransform()
        trans.translate(w / 2, h / 2)
        trans.rotateRadians(b)
        painter.setTransform(trans)
        painter.setPen(self.fg)
        painter.setFont(self.font16)
        painter.drawText(r, p + 8 * s, t) # bug 记录: 当角度过大触发颜色变化时, qt会提示报错painter未激活, 但是似乎不影响使用. 一般来讲这种情况不太会出现, 飞机很少大坡度转向
        painter.resetTransform()

        painter.restore()

    # 坡度指示器和侧滑仪
    def draw_skipskid(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        b = -self.roll
        s = self.scale
        x = min(w / 2 - 50 * s, h / 2 - 50 * s)
        painter.setPen(self.fg3)
        painter.setBrush(self.fg)

        # 坡度指示器背景扇区绘制开始
        painter.setBrush(self.gray)
        painter.save()
        center_x = w / 2
        center_y = h / 2
        radius_out = x                     # 外圆半径
        thickness = 40 * s                 # 圆环的厚度（也就是内圆和外圆的距离）
        radius_in = radius_out + thickness # 计算内圆半径
        start_angle = 40.0                 # 注意：QPainterPath 使用“度”为单位，不是 1/16 度
        span_angle = 100.0
        path = QPainterPath()

        # 定义外圆矩形和内圆矩形
        rect_out = QRectF(center_x - radius_out, center_y - radius_out, radius_out * 2, radius_out * 2)
        rect_in = QRectF(center_x - radius_in, center_y - radius_in, radius_in * 2, radius_in * 2)
        path.arcMoveTo(rect_out, start_angle)
        path.arcTo(rect_out, start_angle, span_angle)
        path.arcTo(rect_in, start_angle + span_angle, -span_angle)
        path.closeSubpath()

        painter.setBrush(self.gray)
        painter.setPen(self.fg) # 边框

        painter.drawPath(path)

        painter.restore() # 恢复状态, 坡度指示器背景扇区绘制完成
        painter.setBrush(self.fg)

        if b < -7 * pi / 32 or b > 7 * pi / 32:
            if -pi / 4 < b < pi / 4:
                painter.setPen(self.fg)
                painter.setBrush(self.fg)
                painter.drawArc(w / 2 - x, h / 2 - x, x * 2, x * 2, 30 * 16, 120 * 16)     # 画一个更宽的弧线 (30度到150度范围)
            elif -pi / 3 < b < pi / 3:
                if self.blink_obj_on:
                    painter.setPen(self.amber)
                    painter.setBrush(self.amber)
                    painter.drawArc(w / 2 - x, h / 2 - x, x * 2, x * 2, 30 * 16, 120 * 16) # 画一个更宽的弧线 (30度到150度范围)
            else:
                b = pi / 3 if b > 0 else -pi / 3
                if self.blink_obj_on:
                    painter.setPen(self.red)
                    painter.setBrush(self.red)
                    painter.drawArc(w / 2 - x, h / 2 - x, x * 2, x * 2, 30 * 16, 120 * 16) # 画一个更宽的弧线 (30度到150度范围)
        else:
            painter.setPen(self.fg3)
            painter.setBrush(self.fg)

        painter.save()
        yellow_pen = QPen(self.yellow)
        yellow_pen.setWidthF(3 * s)
        painter.setPen(yellow_pen)
        painter.setBrush(self.black)
        painter.drawPolygon([                            # 0坡度黄色三角
            QPointF(w / 2, h / 2 - x),                   # 顶点 (指针尖端)
            QPointF(w / 2 - 16 * s, h / 2 - x - 32 * s), # 左上
            QPointF(w / 2 + 16 * s, h / 2 - x - 32 * s)  # 右上
        ])
        painter.restore()
        painter.setBrush(self.fg)
        ps = [-pi / 6, pi / 6, pi / 3, -pi / 3, pi / 4, -pi / 4, pi / 18, -pi / 18, pi / 9, -pi / 9]
        for a in ps:
            if (a < -pi / 4 or a > pi / 4) and not (b < -7 * pi / 32 or b > 7 * pi / 32):
                continue
            trans = QTransform()
            trans.translate(w / 2, h / 2)
            trans.rotateRadians(a)
            painter.setTransform(trans)
            painter.drawText(-10 * s, -x - 10 * s, str(abs(round(a / pi * 180))))
            painter.drawEllipse(0 - 4 * s, -x - 4 * s, 8 * s, 8 * s)
            painter.resetTransform()

        trans = QTransform()
        trans.translate(w / 2, h / 2)
        trans.rotateRadians(b)
        painter.setTransform(trans)
        painter.save()
        yellow_pen = QPen(self.yellow)
        yellow_pen.setWidthF(5 * s)
        painter.setPen(yellow_pen)
        painter.setBrush(self.black)
        painter.drawPolygon([              # 1. 绘制坡度指针 (空心圆圈或圆点)
            QPointF(0, -x),                # 顶点 (指针尖端)
            QPointF(-18 * s, -x + 36 * s), # 左下
            QPointF(18 * s, -x + 36 * s)   # 右下
        ])

        px = -20 * s - self.skipskid * 20 * s
        painter.drawRect(px, -x + 36 * s, 40 * s, 10 * s) # 2. 绘制侧滑仪 (Slip/Skid Indicator)
        painter.resetTransform()
        painter.restore()

    # 飞机符号
    def draw_cursor(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        cx = w / 2
        cy = h / 2

        stroke_width = 2 * s       # 描边宽度
        thickness = 6 * s          # 线条本身的厚度
        gap = 7 * w / 16 - 320 * s # 左右机翼距离中心的间隙 7*w/16 - 300 * s
        wing_length = 80 * s       # 机翼横向长度
        drop_height = 20 * s       # 向下折的高度
        center_size = 8 * s        # 中心方块大小

        # 颜色设置
        yellow_pen = QPen(self.yellow)
        yellow_pen.setWidthF(stroke_width)
        yellow_pen.setJoinStyle(Qt.MiterJoin)

        painter.setPen(yellow_pen)
        painter.setBrush(self.black)

        # --- 1. 绘制中心方块 ---
        center_rect = QRectF(cx - center_size / 2, cy - center_size / 2, center_size, center_size)
        painter.drawRect(center_rect)

        # --- 2. 定义机翼形状的函数 ---
        def create_wing_path(is_right_side):
            path = QPainterPath()
            t_half = thickness / 2

            # 方向系数：1为右侧，-1为左侧
            d = 1 if is_right_side else -1
            start_x = cx + (gap * d)
            start_y = cy + drop_height

            path.moveTo(start_x, start_y)
            path.lineTo(start_x, cy - t_half)
            path.lineTo(start_x + (wing_length * d), cy - t_half)
            path.lineTo(start_x + (wing_length * d), cy + t_half)
            path.lineTo(start_x + (thickness * d), cy + t_half)
            path.lineTo(start_x + (thickness * d), start_y)
            path.closeSubpath()
            return path

        # --- 3. 绘制左右机翼 ---
        right_wing = create_wing_path(is_right_side=True)
        left_wing = create_wing_path(is_right_side=False)

        painter.drawPath(right_wing)
        painter.drawPath(left_wing)

    def compute_horizon(self, p, b):
        w = self.geometry().width()
        h = self.geometry().height()
        if b != pi / 2 and b != -pi / 2:
            x1 = 0
            y1 = h / 2 - w / 2 * tan(b) + p / cos(b)
            x2 = w
            y2 = h / 2 + w / 2 * tan(b) + p / cos(b)
        elif b == pi / 2:
            x1 = 0
            y1 = -1
            x2 = w
            y2 = h + 1
        elif b == -pi / 2:
            x1 = w
            y1 = h + 1
            x2 = 0
            y2 = -1
        try:
            if y1 > h:
                x1 = (h / 2 - p / cos(b)) / tan(b) + w / 2
                y1 = h
            elif y1 < 0:
                x1 = (-h / 2 - p / cos(b)) / tan(b) + w / 2
                y1 = 0
            if y2 > h:
                x2 = (h / 2 - p / cos(b)) / tan(b) + w / 2
                y2 = h
            elif y2 < 0:
                x2 = (-h / 2 - p / cos(b)) / tan(b) + w / 2
                y2 = 0
        except ZeroDivisionError:
            pass
        return x1, y1, x2, y2

    def draw_horizon_heading(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        fov_width_deg = 60.0
        px_per_deg = w / fov_width_deg
        s = self.scale
        pitch_pixel_offset = self.pitch * ((50 / 5) * s) * 180 / pi
        painter.save()
        painter.translate(w / 2, h / 2)
        painter.rotate(degrees(-self.roll))
        painter.translate(0, pitch_pixel_offset)
        painter.setPen(self.fg)
        painter.setFont(self.font14)
        half_fov = (fov_width_deg / 2) + 15
        start_deg = int(self.heading - half_fov)
        end_deg = int(self.heading + half_fov)

        step = 2      # 第二刻度刻度间隔
        steptext = 10 # 最长标注数字的刻度间隔

        for deg in range(start_deg, end_deg + 1):
            delta = deg - self.heading
            x_pos = delta * px_per_deg
            painter.drawLine(QPointF(x_pos, 0), QPointF(x_pos, -3))
            if deg % step == 0:
                painter.drawLine(QPointF(x_pos, 0), QPointF(x_pos, -5))
                if deg % steptext == 0:
                    display_num = deg % 360
                    painter.drawLine(QPointF(x_pos, 0), QPointF(x_pos, -7))
                    text = f"{display_num//10:02d}"
                    text_rect = QRectF(x_pos - 25, -25, 50, 20)
                    painter.drawText(text_rect, Qt.AlignCenter, text)

        painter.restore()

    # 地面与天空区域
    def draw_region(self, sky=False):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        pit = self.pitch
        rol = -self.roll
        s = self.scale
        inv = not sky
        pit *= ((50 / 5) * s) * 180 / pi
        if sky:
            pit = -pit
        if rol >= 0:
            inv ^= ((rol // (pi)) % 2) == 0
            rol %= pi
        else:
            inv ^= ((rol // (-pi)) % 2) == 0
            rol %= -pi
        if pi / 2 < rol:
            rol -= pi
            inv = not inv
        elif rol < -pi / 2:
            rol += pi
            inv = not inv
        if inv:
            pit = -pit
        x1, y1, x2, y2 = self.compute_horizon(pit, rol)
        points = []
        points.append(QPointF(x1, y1))
        if inv:
            if 0 > -pit - sin(rol) * (-w / 2 + (0)) - cos(rol) * (h / 2 - (h)):
                points.append(QPointF(0, h))
            if 0 > -pit - sin(rol) * (-w / 2 + (0)) - cos(rol) * (h / 2 - (0)):
                points.append(QPointF(0, 0))
            if 0 > -pit - sin(rol) * (-w / 2 + (w)) - cos(rol) * (h / 2 - (0)):
                points.append(QPointF(w, 0))
            if 0 > -pit - sin(rol) * (-w / 2 + (w)) - cos(rol) * (h / 2 - (h)):
                points.append(QPointF(w, h))
        else:
            if 0 < -pit - sin(rol) * (-w / 2 + (0)) - cos(rol) * (h / 2 - (0)):
                points.append(QPointF(0, 0))
            if 0 < -pit - sin(rol) * (-w / 2 + (0)) - cos(rol) * (h / 2 - (h)):
                points.append(QPointF(0, h))
            if 0 < -pit - sin(rol) * (-w / 2 + (w)) - cos(rol) * (h / 2 - (h)):
                points.append(QPointF(w, h))
            if 0 < -pit - sin(rol) * (-w / 2 + (w)) - cos(rol) * (h / 2 - (0)):
                points.append(QPointF(w, 0))
        points.append(QPointF(x2, y2))
        painter.setPen(self.fg)
        painter.setBrush(self.sky if sky else self.ground)
        painter.drawPolygon(points)
        self.draw_horizon_heading()

    def draw_fd(self):
        if self.fd_on:
            painter = self.painter
            w = self.geometry().width()
            h = self.geometry().height()
            fdx = self.fdx
            fdy = -self.fdy
            s = self.scale
            gap = 7 * w / 16 - 280 * s
            xc = w / 2
            yc = h / 2
            x = xc + fdx * gap
            y = yc + fdy * gap

            painter.save()
            pen = QPen(self.black, 7 * s)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.drawLine(QPointF(x, yc - gap), QPointF(x, yc + gap)) # x
            painter.drawLine(QPointF(xc - gap, y), QPointF(xc + gap, y)) # y
            pen = QPen(self.green, 4 * s)
            painter.setPen(pen)
            painter.drawLine(QPointF(x, yc - gap), QPointF(x, yc + gap)) # x
            painter.drawLine(QPointF(xc - gap, y), QPointF(xc + gap, y)) # y
            painter.restore()

    def draw_text_above(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        painter.setPen(self.fg)
        painter.setFont(self.font16)
        pad_x = 10
        pad_y = 5
        text_area_w = w - (2 * pad_x)
        painter.drawText(pad_x, pad_y, text_area_w, h, Qt.AlignLeft | Qt.AlignTop, self.text_northwest)
        painter.drawText(pad_x, pad_y, text_area_w, h, Qt.AlignRight | Qt.AlignTop, self.text_northeast)

    def draw_ils(self):
        if self.ls_on:
            s = self.scale         # dpi放缩系数
            painter = self.painter # 画笔
            w = self.geometry().width()
            h = self.geometry().height()
            xc = w / 2
            yc = h / 2

            # 边界限制
            x2 = 15 * w / 16 - 200 * s
            y2 = h - 180 * s
            loc_high = 30 * s # 基准在下侧
            gs_width = 30 * s # 基准在右侧

            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)
            bg_color = QColor(0, 0, 0, 128)
            circle_color = self.fg
            pointer_color = self.pink3

            dot_spacing = 7 * w / 32 - 120 * s # 圆圈间距
            dot_radius = 3 * s                 # 圆圈半径
            diamond_size = 8 * s               # 菱形半径, 后面还要针对LOC和GS还额外添加一个拉伸

            # LOC
            loc_center_y = y2 + loc_high / 2 + 5 * s
            loc_center_x = xc

            # 背景矩形尺寸 (5个圆圈 + 边距)
            loc_rect_w = (dot_spacing * 4) + (20 * s)
            loc_rect_h = loc_high
            loc_rect = QRectF(loc_center_x - loc_rect_w / 2, loc_center_y - loc_rect_h / 2, loc_rect_w, loc_rect_h)

            # 绘制LOC背景
            painter.setPen(Qt.NoPen)
            painter.setBrush(bg_color)
            painter.drawRect(loc_rect)

            # 绘制LOC刻度 (5个圆圈)
            painter.setPen(QPen(circle_color, 2 * s))
            painter.setBrush(Qt.NoBrush)

            for i in range(-2, 3): # -2, -1, 0, 1, 2
                cx = loc_center_x + (i * dot_spacing)
                cy = loc_center_y
                painter.drawEllipse(QPointF(cx, cy), dot_radius, dot_radius)

            # LOC菱形
            def loc(loc_val):
                x_offset = loc_val * (2 * dot_spacing)
                d_x = loc_center_x + x_offset
                d_y = loc_center_y
                loc_diamond = QPolygonF([QPointF(d_x, d_y - diamond_size), QPointF(d_x + diamond_size + 10 * s, d_y), QPointF(d_x, d_y + diamond_size), QPointF(d_x - diamond_size - 10 * s, d_y)])
                painter.setPen(pointer_color)
                painter.setBrush(Qt.NoBrush)
                painter.drawPolygon(loc_diamond)

            if self.loc >= 1. or self.loc <= -1.:
                loc_val = max(-1., min(1., self.loc))
                if self.blink_obj_on:
                    loc(loc_val)
            else:
                loc(self.loc)

            # GS
            gs_center_x = x2 + gs_width / 2 + 5 * s
            gs_center_y = yc

            # 背景矩形
            dot_spacing = 7 * h / 32 - 90 * s        # 圆圈间距
            gs_rect_w = gs_width
            gs_rect_h = (dot_spacing * 4) + (20 * s) # x2 = 15 * w / 16 - 170 * s
            gs_rect = QRectF(gs_center_x - gs_rect_w / 2, gs_center_y - gs_rect_h / 2, gs_rect_w, gs_rect_h)

            # 绘制GS背景
            painter.setPen(Qt.NoPen)
            painter.setBrush(bg_color)
            painter.drawRect(gs_rect)

            # 绘制GS刻度 (5个圆圈)
            painter.setPen(QPen(circle_color, 2 * s))
            painter.setBrush(Qt.NoBrush)

            for i in range(-2, 3):                   # -2, -1, 0, 1, 2
                gx = gs_center_x
                gy = gs_center_y - (i * dot_spacing) # 注意：屏幕坐标Y向下为正，所以向上偏移要减
                painter.drawEllipse(QPointF(gx, gy), dot_radius, dot_radius)

            # 绘制GS菱形
            def gs(gs_val):
                y_offset = gs_val * (2 * dot_spacing)
                d_gx = gs_center_x
                d_gy = gs_center_y - y_offset # 负号因为屏幕坐标系Y向下

                gs_diamond = QPolygonF(
                    [QPointF(d_gx, d_gy - diamond_size - 10 * s),
                     QPointF(d_gx + diamond_size, d_gy),
                     QPointF(d_gx, d_gy + diamond_size + 10 * s),
                     QPointF(d_gx - diamond_size, d_gy)])

                painter.setPen(pointer_color)
                painter.setBrush(Qt.NoBrush)
                painter.drawPolygon(gs_diamond)

            if self.gs >= 1. or self.gs <= -1.:
                gs_val = max(-1., min(1., self.gs))
                if self.blink_obj_on:
                    gs(gs_val)
            else:
                gs(self.gs)

            painter.restore()

    def draw_trk(self):
        if self.trk_on:
            painter = self.painter
            w = self.geometry().width()
            h = self.geometry().height()
            s = self.scale
            xc = w / 2
            yc = h / 2

            # 航向差
            diff_hdg_deg = self.trkhdg - self.heading
            while diff_hdg_deg <= -180:
                diff_hdg_deg += 360
            while diff_hdg_deg > 180:
                diff_hdg_deg -= 360
            diff_pitch_rad = self.pitch - self.trkpitch
            diff_pitch_deg = degrees(diff_pitch_rad)

            pit_r = 10 * s  # ais方法定义的一度是这么大像素
            roll_r = w / 60 # ais方法定义的一度方位是这么多像素
            pity = pit_r * diff_pitch_deg
            hdgx = diff_hdg_deg * roll_r

            theta = -self.roll
            cos_t = cos(theta)
            sin_t = sin(theta)

            # 旋转矩阵
            screen_ang_x = hdgx * cos_t - pity * sin_t + xc
            screen_ang_y = hdgx * sin_t + pity * cos_t + yc

            # 定义边界框 mask 处的定义
            box_x1 = w / 16 + 170 * s
            box_y1 = 150 * s
            box_x2 = 15 * w / 16 - 170 * s
            box_y2 = h - 150 * s

            painter.save()
            # trk相对于head方向在ais内
            if box_x1 <= screen_ang_x <= box_x2 and box_y1 <= screen_ang_y <= box_y2:
                painter.translate(screen_ang_x, screen_ang_y)
                painter.setPen(self.green3)
                painter.setBrush(Qt.NoBrush)
                r = 10 * s
                wing_len = 20 * s
                tail_len = 15 * s
                painter.drawEllipse(QPointF(0, 0), r, r)
                painter.drawLine(QPointF(-r, 0), QPointF(-r - wing_len, 0))
                painter.drawLine(QPointF(r, 0), QPointF(r + wing_len, 0))
                painter.drawLine(QPointF(0, -r), QPointF(0, -r - tail_len))
            # 如果trk相对于head方向离谱到出了ais区域框了,那直接不打印了, 此时要么是飞机设置有误,要么麻烦大了
            else:
                painter.setPen(self.amber)
                painter.setFont(self.font26)
                painter.drawText(QRectF(w / 2 - 150 * s, h / 2 - 55 * s, 300 * s, 50 * s), Qt.AlignVCenter | Qt.AlignCenter, "TRK OUT AIS")
            painter.restore()

    def draw_target(self):
        if self.target_on:
            painter = self.painter
            w = self.geometry().width()
            h = self.geometry().height()
            s = self.scale
            xc = w / 2
            yc = h / 2

            # 航向差
            diff_hdg_deg = self.targethdg - self.heading
            while diff_hdg_deg <= -180:
                diff_hdg_deg += 360
            while diff_hdg_deg > 180:
                diff_hdg_deg -= 360
            diff_pitch_rad = self.pitch - self.targetpitch
            diff_pitch_deg = degrees(diff_pitch_rad)

            pit_r = 10 * s  # ais方法定义的一度是这么大像素
            roll_r = w / 60 # ais方法定义的一度方位是这么多像素
            pity = pit_r * diff_pitch_deg
            hdgx = diff_hdg_deg * roll_r

            theta = -self.roll
            cos_t = cos(theta)
            sin_t = sin(theta)

            # 旋转矩阵
            screen_ang_x = hdgx * cos_t - pity * sin_t + xc
            screen_ang_y = hdgx * sin_t + pity * cos_t + yc

            # 定义边界框 mask 处的定义
            box_x1 = w / 16 + 170 * s
            box_y1 = 150 * s
            box_x2 = 15 * w / 16 - 170 * s
            box_y2 = h - 150 * s

            painter.save()
            painter.setPen(self.pink3)
            # target相对于head方向在ais内
            if box_x1 <= screen_ang_x <= box_x2 and box_y1 <= screen_ang_y <= box_y2:
                painter.translate(screen_ang_x, screen_ang_y)
                painter.setBrush(Qt.NoBrush)
                r = 20 * s
                diamond = QPolygonF([QPointF(0, -r), QPointF(r, 0), QPointF(0, r), QPointF(-r, 0)])
                painter.drawPolygon(diamond)
            # 如果target相对于head方向离谱到出了ais区域框了,仅打印上还是下 (方位底下罗盘能看见)
            else:
                painter.setFont(self.font26)
                if screen_ang_y < box_y1:
                    painter.drawText(QRectF(box_x1, box_y1, 150 * s, 50 * s), Qt.AlignVCenter | Qt.AlignCenter, "TAR UP")
                elif screen_ang_y > box_y2:
                    painter.drawText(QRectF(box_x1, box_y2 - 50 * s, 150 * s, 50 * s), Qt.AlignVCenter | Qt.AlignCenter, "TAR DN")
                else:
                    pass # 不在上也不在下, 那就角度没问题,只有方位有问题
            painter.restore()

    def draw_AIS_alarm_text(self):
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        painter = self.painter
        if self.ais_amber_alarm != "":
            painter.save()
            painter.setPen(self.amber)
            painter.setFont(self.font26)
            painter.drawText(QRectF(w / 2 - 150 * s, h / 2 - 105 * s, 300 * s, 50 * s), Qt.AlignVCenter | Qt.AlignCenter, self.ais_amber_alarm)
            painter.restore()

        if self.ais_red_alert != "":
            painter.save()
            painter.setPen(self.red)
            painter.setFont(self.font26)
            painter.drawText(QRectF(w / 2 - 150 * s, h / 2 - 140 * s, 300 * s, 50 * s), Qt.AlignVCenter | Qt.AlignCenter, self.ais_red_alert)
            painter.restore()
