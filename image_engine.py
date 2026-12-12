import os
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QImage,
    QImageWriter,
    QPainter,
    QPainterPath,
)


class ImageEngine:
    """基于 PySide6 QPainter 的预览图拼接、绘制与保存引擎"""

    # 浅色底 + 深色字：大小 / 分辨率 / 时长 / 视频编码 / 音频编码 / 帧率 / 比特率
    CHIP_COLORS = [
        (QColor(227, 242, 253), QColor(21, 101, 192)),    # 蓝
        (QColor(243, 229, 245), QColor(123, 31, 162)),    # 紫
        (QColor(224, 242, 241), QColor(0, 105, 92)),      # 青
        (QColor(255, 243, 224), QColor(230, 81, 0)),      # 橙 — 视频编码
        (QColor(232, 234, 246), QColor(63, 81, 181)),     # 靛 — 音频编码
        (QColor(232, 245, 233), QColor(46, 125, 50)),     # 绿
        (QColor(252, 228, 236), QColor(194, 24, 91)),     # 粉
    ]

    PREFERRED_FONT_FAMILIES = [
        "Helvetica Neue",
        "SF Pro Text",
        "SF Pro Display",
        "PingFang SC",
        "Segoe UI",
        "Arial",
        "Inter",
        "Noto Sans",
        "DejaVu Sans",
        "Liberation Sans",
    ]

    REQUIRED_CHARS = "0123456789×:.,KMGBfpskbpsH"

    @classmethod
    def detect_font_family(cls):
        """检测当前操作系统中已安装且支持乘号 '×' 等必要字符的无衬线字体。"""
        installed = set(QFontDatabase.families())

        def supports_required(family_name):
            font = QFont(family_name)
            font.setPixelSize(24)
            fm = QFontMetrics(font)
            return all(fm.inFont(ch) for ch in cls.REQUIRED_CHARS)

        # 1. 优先从美观的无衬线候选列表中选择
        for family in cls.PREFERRED_FONT_FAMILIES:
            if family in installed and supports_required(family):
                return family

        # 2. 尝试系统默认无衬线字体
        default_font = QFont()
        default_font.setStyleHint(QFont.StyleHint.SansSerif)
        default_family = default_font.defaultFamily()
        if default_family and supports_required(default_family):
            return default_family

        # 3. 兜底扫描系统字体库
        for family in sorted(installed):
            if supports_required(family):
                return family

        return default_family or ""

    @staticmethod
    def build_font(family, pixel_size, weight=QFont.Weight.Normal):
        font = QFont(family) if family else QFont()
        font.setPixelSize(max(int(pixel_size), 1))
        font.setWeight(weight)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        return font

    @staticmethod
    def format_time(seconds):
        """时长/时间戳：不足 1 小时为 M:SS，否则为 H:MM:SS。"""
        total = max(int(seconds), 0)
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        if h > 0:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"

    @staticmethod
    def format_file_size(size_bytes, size_unit='binary'):
        """文件大小格式化：支持二进制(1024)与十进制(1000)；GB 保留 2 位小数，MB 保留 1 位小数，KB 不保留小数。"""
        base = 1000.0 if size_unit == 'decimal' else 1024.0
        size_bytes = max(float(size_bytes), 0.0)
        if size_bytes >= base ** 3:
            return f"{size_bytes / (base ** 3):.2f} GB"
        if size_bytes >= base ** 2:
            return f"{size_bytes / (base ** 2):.1f} MB"
        size_kb = max(1, round(size_bytes / base)) if size_bytes > 0 else 0
        return f"{size_kb} KB"

    def _build_header_chips(self, video_info, scale, font, size_unit='binary'):
        """构建头部胶囊标签：只显示参数值，不显示字段名。"""
        size_bytes = video_info.get('size_bytes')
        if size_bytes is None:
            size_bytes = video_info.get('size_mb', 0) * 1024 * 1024

        items = [
            self.format_file_size(size_bytes, size_unit=size_unit),
            f"{video_info['width']} × {video_info['height']}",
            self.format_time(video_info['duration']),
            video_info['codec'].upper(),
            video_info.get('audio_codec', 'none').upper(),
            f"{video_info['fps']} fps",
            f"{video_info['bitrate_kbps']:.0f} kbps",
        ]

        fm = QFontMetrics(font)
        pad_x = max(int(20 * scale), 8)
        pad_y = max(int(10 * scale), 4)
        uniform_text_h = fm.height()

        chips = []
        for i, text in enumerate(items):
            tw = max(fm.horizontalAdvance(text), fm.tightBoundingRect(text).width())
            bg, fg = self.CHIP_COLORS[i % len(self.CHIP_COLORS)]
            chips.append({
                'text': text,
                'w': tw + pad_x * 2,
                'h': uniform_text_h + pad_y * 2,
                'bg': bg,
                'fg': fg,
            })
        return chips

    @staticmethod
    def _layout_chips(chips, available_width, gap, start_x):
        """将标签按行排布，超出宽度时自动换行。返回 (layout, total_height)。"""
        rows = []
        current_row = []
        current_w = 0
        chip_h = chips[0]['h'] if chips else 0

        for chip in chips:
            need = chip['w'] if not current_row else chip['w'] + gap
            if current_row and current_w + need > available_width:
                rows.append(current_row)
                current_row = [chip]
                current_w = chip['w']
            else:
                current_w += need
                current_row.append(chip)
        if current_row:
            rows.append(current_row)

        row_gap = gap
        total_height = len(rows) * chip_h + max(0, len(rows) - 1) * row_gap

        layout = []
        y = 0
        for row in rows:
            row_w = sum(c['w'] for c in row) + gap * (len(row) - 1)
            x = start_x + max(0, (available_width - row_w) // 2)
            for chip in row:
                layout.append((chip, x, y))
                x += chip['w'] + gap
            y += chip_h + row_gap

        return layout, total_height

    def _prepare_header(self, video_info, scale, margin, target_width, font_family, size_unit='binary'):
        """预计算头部胶囊布局与高度，供画布尺寸与绘制共用。"""
        font = self.build_font(font_family, int(24 * scale), QFont.Weight.Medium)
        chips = self._build_header_chips(video_info, scale, font, size_unit=size_unit)
        side_pad = max(margin * 2, int(20 * scale))
        gap = max(int(14 * scale), 6)
        v_pad = max(int(20 * scale), 8)
        available_width = max(target_width - side_pad * 2, 100)
        layout, content_h = self._layout_chips(chips, available_width, gap, side_pad)
        return {
            'font': font,
            'layout': layout,
            'v_pad': v_pad,
            'height': content_h + v_pad * 2,
        }

    @staticmethod
    def _draw_header(painter, header, target_width, scale):
        """根据预计算结果绘制胶囊式元数据头部。"""
        header_height = header['height']
        font = header['font']
        v_pad = header['v_pad']

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(248, 249, 250))
        painter.drawRect(0, 0, target_width, header_height)

        divider_h = max(1, int(2 * scale))
        painter.setBrush(QColor(230, 232, 235))
        painter.drawRect(0, header_height - divider_h, target_width, divider_h)

        painter.setFont(font)
        for chip, x, y_off in header['layout']:
            y = v_pad + y_off
            rect = QRectF(x, y, chip['w'], chip['h'])
            radius = chip['h'] / 2.0

            path = QPainterPath()
            path.addRoundedRect(rect, radius, radius)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(chip['bg'])
            painter.drawPath(path)

            painter.setPen(chip['fg'])
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, chip['text'])

    def create_grid_preview(self, video_info, thumb_files, settings):
        """核心拼接逻辑"""
        rows = settings.get('rows', 4)
        cols = settings.get('cols', 4)
        target_width = settings.get('width', 1920)
        margin = settings.get('margin', 10)
        show_header = settings.get('show_header', True)
        show_timestamp = settings.get('show_timestamp', True)
        output_format = settings.get('output_format', 'JPEG').upper()
        jpeg_quality = max(1, min(100, int(settings.get('quality', 90))))
        size_unit = settings.get('size_unit', 'binary')
        font_family = settings.get('font_family') or self.detect_font_family()

        scale = target_width / 1920.0
        aspect_ratio = (
            video_info['height'] / video_info['width']
            if video_info.get('width', 0) > 0 else 9.0 / 16.0
        )
        thumb_width = max(1, (target_width - (cols + 1) * margin) // cols)
        thumb_height = max(1, int(thumb_width * aspect_ratio))
        grid_total_width = cols * thumb_width + (cols + 1) * margin
        grid_offset_x = max(0, (target_width - grid_total_width) // 2)

        header = None
        if show_header:
            header = self._prepare_header(
                video_info, scale, margin, target_width, font_family, size_unit=size_unit
            )
            header_height = header['height']
        else:
            header_height = 0

        total_height = rows * thumb_height + (rows + 1) * margin + header_height

        canvas = QImage(target_width, total_height, QImage.Format.Format_RGB32)
        canvas.fill(QColor(255, 255, 255))

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        drawn_frames = 0
        try:
            if header is not None:
                self._draw_header(painter, header, target_width, scale)

            font_ts = self.build_font(font_family, int(28 * scale), QFont.Weight.Normal)
            fm_ts = QFontMetrics(font_ts)

            for i, (path, ts) in enumerate(thumb_files):
                if not path or not os.path.exists(path):
                    continue

                img = QImage(path)
                if img.isNull():
                    continue

                row, col = i // cols, i % cols
                x = grid_offset_x + col * (thumb_width + margin) + margin
                y = row * (thumb_height + margin) + margin + header_height

                scaled = img.scaled(
                    thumb_width,
                    thumb_height,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                painter.drawImage(x, y, scaled)
                drawn_frames += 1

                if show_timestamp:
                    ts_text = self.format_time(ts)
                    ts_w = max(fm_ts.horizontalAdvance(ts_text), fm_ts.tightBoundingRect(ts_text).width())
                    ts_h = fm_ts.height()
                    pad_x = max(int(10 * scale), 6)
                    pad_y = max(int(4 * scale), 3)
                    edge = max(int(8 * scale), 6)

                    box_w = ts_w + pad_x * 2
                    box_h = ts_h + pad_y * 2
                    box_x = x + thumb_width - box_w - edge
                    box_y = y + thumb_height - box_h - edge

                    box_rect = QRectF(box_x, box_y, box_w, box_h)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(0, 0, 0, 160))
                    painter.drawRect(box_rect)

                    painter.setFont(font_ts)
                    painter.setPen(QColor(255, 255, 255))
                    painter.drawText(box_rect, Qt.AlignmentFlag.AlignCenter, ts_text)
        finally:
            painter.end()

        if drawn_frames == 0:
            raise RuntimeError(f"Failed to extract any frames from {video_info['filename']}")

        output_dir = settings.get('output_dir')
        if not output_dir and video_info.get('path'):
            output_dir = os.path.dirname(video_info['path'])
        if not output_dir:
            raise RuntimeError("Output directory could not be determined.")
        os.makedirs(output_dir, exist_ok=True)

        base = os.path.splitext(video_info['filename'])[0]
        if output_format == 'PNG':
            ext = '.png'
            fmt_bytes = b'png'
        else:
            ext = '.jpg'
            fmt_bytes = b'jpeg'

        final_path = os.path.join(output_dir, f"{base}{ext}")

        writer = QImageWriter(final_path, fmt_bytes)
        if fmt_bytes == b'jpeg':
            writer.setQuality(jpeg_quality)
            writer.setOptimizedWrite(True)
        if not writer.write(canvas):
            raise RuntimeError(f"Failed to save image to {final_path}: {writer.errorString()}")

        return final_path
