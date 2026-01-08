import os
import sys

from math import cos, radians, tan, pi, sin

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

    def __init__(self, parent=None):
        super(QPrimaryFlightDisplay, self).__init__(parent)
        self.pitch = 0
        self.roll = 0
        self.skipskid = 0
        self.heading = 0
        self.airspeed = 0
        self.airspeed2 = 0
        self.alt = 0
        self.alt2 = 0 # 第二高度, 一般是m
        self.vspeed = 0
        self.battery = 0
        self.arm = False
        self.zoom = 1

        # 安全值 TODO
        self.max_airspeed = 320
        self.min_airspeed = 40
        self.max_alt = 1640
        self.min_alt = 30
        self.max_vs = 2500
        self.min_vs = -2500

        # 警告值 TODO
        self.p_max_airspeed = 300
        self.p_min_airspeed = 60
        self.p_max_alt = 400
        self.p_min_alt = 90
        self.p_max_vs = 1500
        self.p_min_vs = -1500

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
        self.wrn3 = QPen(self.wrn, 3 * s)
        self.wrn3.setJoinStyle(Qt.RoundJoin)
        self.wrn3.setCapStyle(Qt.RoundCap)
        self.err = QColor("#aa1100") # 红色
        self.err3 = QPen(self.err, 3 * s)
        self.err3.setJoinStyle(Qt.RoundJoin)
        self.err3.setCapStyle(Qt.RoundCap)
        self.pst = QColor("#27ae60") # 绿色

        # 设置天空色和地面色（Base和Window）
        self.sky = QColor("#00a3bc")
        self.ground = QColor("#a38d51")

        # 设置不同字号的字体
        self.font10 = QFont("Arial", 10 * z)
        self.font12 = QFont("Arial", 12 * z)
        self.font14 = QFont("Arial", 14 * z)
        self.font16 = QFont("Arial", 16 * z)
        self.font18 = QFont("Arial", 18 * z)
        self.font20 = QFont('Arial', 20 * z)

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
        self.draw_cursor()         # 飞机符号
        self.draw_rounded_mask()   # AIS遮罩
        self.draw_skipskid()       # 坡度指示器和侧滑仪
        self.draw_heading()        # 航向
        self.draw_airspeed()       # 空速
        self.draw_vspeed()         # 垂直速度
        self.draw_altimeter()      # 高度计
        self.draw_status()         # 左右下角状态信息
        self.painter.end()

    # 绘制圆角矩形外部遮罩
    def draw_rounded_mask(self):
        s = self.scale
        painter = self.painter
        painter.save()
        painter.resetTransform()

        w = self.width()
        h = self.height()

        x1 = w / 16 + 150
        y1 = 60
        x2 = 15 * w / 16 - 90 * s - 40 * s - 25
        y2 = h - 80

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
        if self.battery is not None:
            painter.setBrush(self.bsbr)
            painter.setPen(self.fg)
            rect = QRectF(w - 100 * s, h - 50 * s, 100 * s, 50 * s)
            painter.drawRect(rect)
            painter.setBrush(self.hg)
            painter.setPen(self.hg)
            painter.drawRect(w - 98 * s, h - 48 * s, (96 * s) * (self.battery / 100), 46 * s)
            painter.setFont(self.font16)
            painter.setPen(self.fg)
            painter.drawText(rect, Qt.AlignCenter, f"{round(self.battery)}%")

        if self.arm is not None:
            painter.setBrush(self.bsbr)
            painter.setPen(self.fg)
            rect = QRectF(0, h - 50 * s, 100 * s, 50 * s)
            painter.drawRect(rect)
            painter.setBrush(self.pst if self.arm else self.err)
            painter.setPen(self.pst if self.arm else self.err)
            painter.drawRect(2 * s, h - 48 * s, 96 * s, 46 * s)
            painter.setFont(self.font16)
            painter.setPen(self.fg)
            painter.drawText(rect, Qt.AlignCenter, "Armed" if self.arm else "Disarmed")

    # 垂直速度
    def draw_vspeed(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        v = self.vspeed
        per = 30 * s
        inc = 0.5
        r = per / inc
        x2 = 15 * w / 16 + 10 + 23
        x1 = 15 * w / 16 - 40 * s - 10 * s + 23
        y1 = 4 * h / 16
        y2 = h - y1
        right_edge = x2
        painter.setFont(self.font12)
        self.bsbr.setAlpha(128)
        painter.setBrush(self.bsbr)
        self.bsbr.setAlpha(255)
        painter.setPen(self.fg)
        painter.setBrush(QColor("#949699"))
        painter.drawRect(x1, y1, right_edge - x1, y2 - y1)
        painter.setBrush(self.bsbr)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(right_edge, y1, right_edge, y2))
        painter.save()
        painter.setClipRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        l1 = int(((y1 + y2) / 2 + v * r - y2) / per) - 1
        l2 = int(((y1 + y2) / 2 + v * r - y1) / per) + 1
        center_y = (y1 + y2) / 2
        for i in range(l1, l2 + 1):
            pos = -i * per + v * r
            tick_y = center_y + pos
            if (i % 2) == 0:
                painter.drawLine(QLineF(right_edge, tick_y, right_edge - 15 * s, tick_y))
                text_rect = QRectF(x1, tick_y - 20 * s, (right_edge - 18 * s) - x1, 40 * s)
                painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignRight, str(int(round(abs(i * inc)))))
            else:
                painter.drawLine(QLineF(right_edge, tick_y, right_edge - 8 * s, tick_y))
        painter.restore()
        painter.setBrush(self.bsbr)
        arrow_tip_x = x2
        arrow_shoulder_x = x2 - 15 * s
        box_left_x = x1 - 33 * s
        box_top = center_y - 15 * s
        box_bottom = center_y + 15 * s
        painter.setBrush(QColor("#000000"))

        painter.drawPolygon([
            QPointF(arrow_tip_x, center_y),        # 箭头尖端 (右中)
            QPointF(arrow_shoulder_x, box_bottom), # 箭头下折点 (右下)
            QPointF(box_left_x, box_bottom),       # 左下角
            QPointF(box_left_x, box_top),          # 左上角
            QPointF(arrow_shoulder_x, box_top),    # 箭头上折点 (右上)
        ])
        painter.setBrush(self.bsbr)

        painter.setFont(self.font12)
        painter.drawText(QRectF(x1 - 10, (y1 + y2) / 2 - 25 * s, x2 - x1 - 8 * s, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(float(round(abs(v), 1))))

    # 高度计
    def draw_altimeter(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        v = self.alt
        per = 70 * s
        inc = 15
        r = per / inc
        x2 = 15 * w / 16 - 40 * s + 20
        x1 = 15 * w / 16 - 90 * s - 40 * s
        y1 = h / 15 + 20 * s
        y2 = h - y1
        painter.setFont(self.font16)
        self.bsbr.setAlpha(128)
        painter.setBrush(self.bsbr)
        self.bsbr.setAlpha(255)
        painter.setPen(self.fg)
        painter.setBrush(QColor("#949699"))
        painter.drawRect(x1, y1, x2 - x1 - 10 * s, y2 - y1)
        painter.setBrush(self.bsbr)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(x1, y1, x1, y2))
        painter.save()
        painter.setClipRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        l1 = int(((y1 + y2) / 2 + v * r - y2) / per) - 1
        l2 = int(((y1 + y2) / 2 + v * r - y1) / per) + 1
        for i in range(l1, l2 + 1):
            pos = -i * per + v * r
            if (i % 2) == 0:
                painter.drawLine(QLineF(x1, (y1 + y2) / 2 + pos, x1 + 25 * s, (y1 + y2) / 2 + pos))
                painter.drawText(QRectF(x1 + 33 * s, (y1 + y2) / 2 + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignLeft, str(i * inc))
            else:
                painter.drawLine(QLineF(x1, (y1 + y2) / 2 + pos, x1 + 15 * s, (y1 + y2) / 2 + pos))
                painter.drawText(QRectF(x1 + 23 * s, (y1 + y2) / 2 + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignLeft, str(i * inc))
            for j in range(-5, 6):
                painter.drawLine(QLineF(x1, (y1 + y2) / 2 + pos + j / 5 * per, x1 + 8 * s, (y1 + y2) / 2 + pos + j / 5 * per))
        painter.restore()
        painter.setBrush(self.bsbr)
        painter.setBrush(QColor("#000000"))

        # 英尺框(主要)
        painter.drawPolygon([
            QPointF(x2 - 10, (y1 + y2) / 2 - 25 * s),
            QPointF(x2 - 10, (y1 + y2) / 2 + 25 * s),
            QPointF(x1 + 33 * s, (y1 + y2) / 2 + 25 * s),
            QPointF(x1, (y1 + y2) / 2),
            QPointF(x1 + 33 * s, (y1 + y2) / 2 - 25 * s),
        ])
        painter.setFont(self.font18)
        painter.drawText(QRectF(x1 + 17, (y1 + y2) / 2 - 25 * s, x2 - 33 * s - x1, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(v)))

        # 米 单位高度框, 次要
        painter.drawPolygon([
            QPointF(x2 - 10, (y1 + y2) / 2 + 55 * s),
            QPointF(x2 - 10, (y1 + y2) / 2 + 25 * s),
            QPointF(x1 + 40, (y1 + y2) / 2 + 25 * s),
            QPointF(x1 + 40, (y1 + y2) / 2 + 55 * s),
        ])
        painter.setBrush(self.bsbr)
        painter.setFont(self.font12)
        painter.drawText(QRectF(x1 + 17, (y1 + y2) / 2 + 15 * s, x2 - 33 * s - x1, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.alt2, 1)))

    # 空速
    def draw_airspeed(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        v = self.airspeed
        per = 40 * s
        inc = 5    # 刻度间隔

        r = per / inc
        x1 = w / 16 + 35
        x2 = x1 + 90 * s
        y1 = h / 15 + 20 * s
        y2 = h - y1 - 7 * s
        self.bsbr.setAlpha(128)
        painter.setBrush(self.bsbr)
        self.bsbr.setAlpha(255)
        painter.setPen(self.fg)
        painter.setBrush(QColor("#949699"))
        painter.drawRect(x1 + 10 * s, y1, x2 - x1 - 10 * s, y2 - y1)
        painter.setBrush(self.bsbr)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(x2, y1, x2, y2))
        painter.save()
        painter.setClipRect(QRectF(x1, y1, x2 - x1, y2 - y1))
        l1 = int(((y1 + y2) / 2 + v * r - y2) / per) - 1
        l2 = int(((y1 + y2) / 2 + v * r - y1) / per) + 1
        for i in range(l1, l2 + 1):
            pos = -i * per + v * r
            if (i % 2) == 0:
                painter.drawLine(QLineF(x2, (y1 + y2) / 2 + pos, x2 - 25 * s, (y1 + y2) / 2 + pos))
                painter.drawText(QRectF(x1, (y1 + y2) / 2 + pos - 20 * s, x2 - 33 * s - x1, 40 * s), Qt.AlignVCenter | Qt.AlignRight, str(i * inc))
            else:
                painter.drawLine(QLineF(x2, (y1 + y2) / 2 + pos, x2 - 15 * s, (y1 + y2) / 2 + pos))
        painter.restore()
        painter.setBrush(self.bsbr)
        painter.setBrush(QColor("#000000"))

        # 空速
        painter.drawPolygon([
            QPointF(x1 - 15, (y1 + y2) / 2 - 25 * s),
            QPointF(x1 - 15, (y1 + y2) / 2 + 25 * s),
            QPointF(x2 - 33 * s, (y1 + y2) / 2 + 25 * s),
            QPointF(x2, (y1 + y2) / 2),
            QPointF(x2 - 33 * s, (y1 + y2) / 2 - 25 * s),
        ])

        # 第二速度(一般是地速或者GPS速度)
        painter.drawPolygon([
            QPointF(x1 - 20, (y1 + y2) / 2 + 25 * s),
            QPointF(x1 - 20, (y1 + y2) / 2 + 55 * s),
            QPointF(x2 - 33 * s, (y1 + y2) / 2 + 55 * s),
            QPointF(x2 - 33 * s, (y1 + y2) / 2 + 25 * s),
        ])
        painter.setBrush(self.bsbr)
        painter.setFont(self.font20)
        painter.drawText(QRectF(x1 - 25, (y1 + y2) / 2 - 25 * s, x2 - 33 * s - x1 + 20, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(v)))
        painter.setFont(self.font12)
        painter.drawText(QRectF(x1 - 27, (y1 + y2) / 2 + 15 * s, x2 - 33 * s - x1 + 15, 50 * s), Qt.AlignVCenter | Qt.AlignRight, str(round(self.airspeed2, 2)))

    # 航向
    def draw_heading(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        if self.heading is None:
            return
        hd = -radians(self.heading)
        x = min(4 * w / 16, 4 * h / 16)
        painter.setPen(self.fg3)
        self.bsbr.setAlpha(128)
        painter.setBrush(self.bsbr)
        self.bsbr.setAlpha(255)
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
                    painter.drawText(QRectF(-20 * s, -x + 15 * s, 40 * s, 40 * s), Qt.AlignCenter | Qt.AlignTop, t)
                painter.drawLine(QLineF(0, -x, 0, -x + 15 * s))
            elif i == 9 or i == 27 or i == 45 or i == 63:
                painter.setPen(self.wrn3)
                painter.drawLine(QLineF(0, -x, 0, -x + 30 * s))
                painter.setPen(self.fg3)
            else:
                painter.drawLine(QLineF(0, -x, 0, -x + 7 * s))
            painter.resetTransform()
        painter.setBrush(self.hg)
        painter.setPen(self.hg2)
        painter.drawLine(QLineF(w / 2, 17 * h / 16 - x, w / 2, 17 * h / 16 + x))
        painter.setPen(self.hg4)
        painter.drawPolygon([QPointF(w / 2 - 7 * s, 17 * h / 16 - x + 17 * s), QPointF(w / 2, 17 * h / 16 - x + 2 * s), QPointF(w / 2 + 7 * s, 17 * h / 16 - x + 17 * s)])
        painter.setPen(self.fg3)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(w / 2 - x, 17 * h / 16 - x, 2 * x, 2 * x)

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
                size = 75 * s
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
                self.draw_marker(p_pixel + offset, size, text, 255)

            # 地面方向 (Negative Pitch)
            if -limit < p_pixel - offset < limit:
                self.draw_marker(p_pixel - offset, size, text, 255)

    # AIS俯仰刻度线: 绘制单条
    def draw_marker(self, p, r, t="", alpha=128):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        b = -self.roll
        s = self.scale
        self.fg.setAlpha(alpha)
        self.fg3.setColor(self.fg)
        painter.setPen(self.fg3)
        painter.drawLine(QLineF(w / 2 - p * sin(b) - r * cos(b), h / 2 + p * cos(b) - r * sin(b), w / 2 - p * sin(b) + r * cos(b), h / 2 + p * cos(b) + r * sin(b)))
        trans = QTransform()
        trans.translate(w / 2, h / 2)
        trans.rotateRadians(b)
        painter.setTransform(trans)
        painter.setPen(self.fg)
        painter.setFont(self.font16)
        painter.drawText(r, p + 8 * s, t)
        painter.resetTransform()
        self.fg.setAlpha(255)
        self.fg3.setColor(self.fg)

    # 坡度指示器和侧滑仪
    def draw_skipskid(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        b = -self.roll
        s = self.scale
        painter.setPen(self.fg)
        x = min(w / 2 - 50 * s, h / 2 - 50 * s)
        painter.setPen(self.fg3)
        painter.setBrush(self.fg)
        painter.drawArc(w / 2 - x, h / 2 - x, x * 2, x * 2, 45 * 16, 90 * 16)
        if b < -7 * pi / 32 or b > 7 * pi / 32:
            if -pi / 4 < b < pi / 4:
                painter.setPen(self.fg3)
                painter.setBrush(self.fg)
            elif -pi / 3 < b < pi / 3:
                painter.setPen(self.wrn3)
                painter.setBrush(self.wrn)
            else:
                painter.setPen(self.err3)
                painter.setBrush(self.err)
                b = pi / 3 if b > 0 else -pi / 3
            painter.drawArc(w / 2 - x, h / 2 - x, x * 2, x * 2, 30 * 16, 120 * 16)
        else:
            painter.setPen(self.fg3)
            painter.setBrush(self.fg)
        painter.drawEllipse(w / 2 - 2 * s, h / 2 - x - 2 * s, 4 * s, 4 * s)
        ps = [-pi / 6, pi / 6, pi / 3, -pi / 3, pi / 4, -pi / 4, pi / 18, -pi / 18, pi / 9, -pi / 9]
        for a in ps:
            if (a < -pi / 4 or a > pi / 4) and not (b < -7 * pi / 32 or b > 7 * pi / 32):
                continue
            trans = QTransform()
            trans.translate(w / 2, h / 2)
            trans.rotateRadians(a)
            painter.setTransform(trans)
            painter.drawText(-10 * s, -x - 10 * s, str(abs(round(a / pi * 180))))
            painter.drawEllipse(0 - 2 * s, -x - 2 * s, 4 * s, 4 * s)
            painter.resetTransform()
        trans = QTransform()
        trans.translate(w / 2, h / 2)
        trans.rotateRadians(b)
        painter.setTransform(trans)
        painter.drawEllipse(-5 * s, -x - 5 * s, 10 * s, 10 * s)
        px = -20 * s - self.skipskid * 20 * s
        painter.drawRect(px, -x + 15 * s, 40 * s, 10 * s)
        painter.resetTransform()

    # 飞机符号
    def draw_cursor(self):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        s = self.scale
        path = QPainterPath()
        path.moveTo(w / 2 - 70 * s, h / 2)
        path.lineTo(w / 2 - 40 * s, h / 2)
        path.lineTo(w / 2, h / 2 + 30 * s)
        path.lineTo(w / 2 + 40 * s, h / 2)
        path.lineTo(w / 2 + 70 * s, h / 2)
        painter.setPen(self.hg8)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.setPen(self.hg)
        painter.setBrush(self.hg)
        painter.drawEllipse(w / 2 - 4, h / 2 - 4, 8 * s, 8 * s)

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

    # 地面与天空区域
    def draw_region(self, sky=False):
        painter = self.painter
        w = self.geometry().width()
        h = self.geometry().height()
        p = self.pitch
        b = -self.roll
        s = self.scale
        inv = not sky
        p *= ((50 / 5) * s) * 180 / pi
        if sky:
            p = -p
        if b >= 0:
            inv ^= ((b // (pi)) % 2) == 0
            b %= pi
        else:
            inv ^= ((b // (-pi)) % 2) == 0
            b %= -pi
        if pi / 2 < b:
            b -= pi
            inv = not inv
        elif b < -pi / 2:
            b += pi
            inv = not inv
        if inv:
            p = -p
        x1, y1, x2, y2 = self.compute_horizon(p, b)
        points = []
        points.append(QPointF(x1, y1))
        if inv:
            if 0 > -p - sin(b) * (-w / 2 + (0)) - cos(b) * (h / 2 - (h)):
                points.append(QPointF(0, h))
            if 0 > -p - sin(b) * (-w / 2 + (0)) - cos(b) * (h / 2 - (0)):
                points.append(QPointF(0, 0))
            if 0 > -p - sin(b) * (-w / 2 + (w)) - cos(b) * (h / 2 - (0)):
                points.append(QPointF(w, 0))
            if 0 > -p - sin(b) * (-w / 2 + (w)) - cos(b) * (h / 2 - (h)):
                points.append(QPointF(w, h))
        else:
            if 0 < -p - sin(b) * (-w / 2 + (0)) - cos(b) * (h / 2 - (0)):
                points.append(QPointF(0, 0))
            if 0 < -p - sin(b) * (-w / 2 + (0)) - cos(b) * (h / 2 - (h)):
                points.append(QPointF(0, h))
            if 0 < -p - sin(b) * (-w / 2 + (w)) - cos(b) * (h / 2 - (h)):
                points.append(QPointF(w, h))
            if 0 < -p - sin(b) * (-w / 2 + (w)) - cos(b) * (h / 2 - (0)):
                points.append(QPointF(w, 0))
        points.append(QPointF(x2, y2))
        painter.setPen(self.fg)
        painter.setBrush(self.sky if sky else self.ground)
        painter.drawPolygon(points)
