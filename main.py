import sys
import os
import shutil
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QListWidget,
    QSpinBox,
    QComboBox,
    QCheckBox,
    QLineEdit,
    QProgressBar,
    QGroupBox,
    QMessageBox,
    QAbstractItemView,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QThread, Signal, Slot, QSettings
from PySide6.QtGui import QFont

from i18n import TRANSLATIONS, detect_system_lang
from video_engine import VideoEngine
from image_engine import ImageEngine


VALID_VIDEO_EXTS = ('.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm', '.m4v')


class Worker(QThread):
    """协调视频引擎与图像引擎的异步线程"""
    progress = Signal(int, str)
    finished = Signal(str)
    cancelled = Signal(int, int)
    error = Signal(str)

    def __init__(self, video_paths, settings):
        super().__init__()
        self.video_paths = video_paths
        self.settings = settings
        self.v_engine = VideoEngine()
        self.i_engine = ImageEngine()

    def run(self):
        completed = 0
        total_videos = len(self.video_paths)
        lang = self.settings.get('lang', 'zh')
        msg_extract = TRANSLATIONS[lang]['status_extracting']
        msg_compose = TRANSLATIONS[lang]['status_compositing']

        try:
            for idx, video_path in enumerate(self.video_paths):
                if self.isInterruptionRequested():
                    self.cancelled.emit(completed, total_videos)
                    return

                # 1. 获取视频信息
                info = self.v_engine.get_video_info(video_path)

                # 2. 计算截图点
                rows = self.settings.get('rows', 4)
                cols = self.settings.get('cols', 4)
                num_thumbs = rows * cols
                start, end = info['duration'] * 0.05, info['duration'] * 0.95
                timestamps = (
                    [start + i * (end - start) / (num_thumbs - 1) for i in range(num_thumbs)]
                    if num_thumbs > 1
                    else [info['duration'] / 2]
                )

                # 3. 提取无损 PNG 截图
                temp_dir = os.path.join(os.path.dirname(video_path), ".veetgem_tmp")
                os.makedirs(temp_dir, exist_ok=True)
                thumb_files = []

                try:
                    for i, ts in enumerate(timestamps):
                        if self.isInterruptionRequested():
                            self.cancelled.emit(completed, total_videos)
                            return

                        t_path = os.path.join(temp_dir, f"t_{i}.png")
                        self.v_engine.extract_frame(video_path, ts, t_path)
                        thumb_files.append((t_path, ts))

                        p = int(
                            (idx / total_videos) * 100
                            + ((i + 1) / (num_thumbs + 1) / total_videos) * 100
                        )
                        self.progress.emit(
                            p,
                            f"[{idx + 1}/{total_videos}] {msg_extract.format(i + 1, num_thumbs)}",
                        )

                    if self.isInterruptionRequested():
                        self.cancelled.emit(completed, total_videos)
                        return

                    # 4. 拼接预览图
                    p_compose = int(
                        (idx / total_videos) * 100
                        + (num_thumbs / (num_thumbs + 1) / total_videos) * 100
                    )
                    self.progress.emit(p_compose, f"[{idx + 1}/{total_videos}] {msg_compose}")

                    actual_settings = self.settings.copy()
                    if not actual_settings.get('output_dir'):
                        actual_settings['output_dir'] = os.path.dirname(video_path)

                    self.i_engine.create_grid_preview(info, thumb_files, actual_settings)
                    completed += 1
                    self.progress.emit(
                        int(((idx + 1) / total_videos) * 100),
                        f"[{idx + 1}/{total_videos}] {msg_compose}",
                    )
                finally:
                    shutil.rmtree(temp_dir, ignore_errors=True)

            self.finished.emit(str(total_videos))
        except Exception as e:
            self.error.emit(str(e))


class DropListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)

    def add_unique_paths(self, paths):
        existing = {
            os.path.normpath(self.item(i).text()) for i in range(self.count())
        }
        for path in paths:
            norm = os.path.normpath(path)
            if norm not in existing:
                self.addItem(norm)
                existing.add(norm)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if not event.mimeData().hasUrls():
            super().dropEvent(event)
            return

        files = [u.toLocalFile() for u in event.mimeData().urls()]
        collected = []
        for f in files:
            if os.path.isdir(f):
                for r, _, fnames in os.walk(f):
                    for fn in sorted(fnames):
                        if fn.lower().endswith(VALID_VIDEO_EXTS):
                            collected.append(os.path.join(r, fn))
            elif f.lower().endswith(VALID_VIDEO_EXTS):
                collected.append(f)
        if collected:
            self.add_unique_paths(collected)
        event.acceptProposedAction()


class VeetgemApp(QMainWindow):
    BTN_PRIMARY_STYLE = (
        "QPushButton { background-color: #007AFF; color: white; font-weight: bold; "
        "font-size: 15px; border-radius: 6px; border: none; }"
        "QPushButton:hover { background-color: #0066D6; }"
        "QPushButton:pressed { background-color: #0055B3; }"
    )
    BTN_STOP_STYLE = (
        "QPushButton { background-color: #D9534F; color: white; font-weight: bold; "
        "font-size: 15px; border-radius: 6px; border: none; }"
        "QPushButton:hover { background-color: #C9302C; }"
        "QPushButton:pressed { background-color: #AC2925; }"
    )
    BTN_DISABLED_STYLE = (
        "QPushButton { background-color: #A0A0A0; color: white; font-weight: bold; "
        "font-size: 15px; border-radius: 6px; border: none; }"
    )

    def __init__(self):
        super().__init__()
        self.qsettings = QSettings("Veetgem", "Veetgem")
        saved_lang = self.qsettings.value("lang", "", type=str)
        self.lang = saved_lang if saved_lang in TRANSLATIONS else detect_system_lang()
        self.font_family = ImageEngine.detect_font_family()

        self.is_running = False
        self.is_stopping = False
        self.worker = None

        # UI 组件引用
        self.file_list_group = None
        self.file_list_label = None
        self.btn_lang = None
        self.file_list = None
        self.btn_add = None
        self.btn_remove = None
        self.btn_clear = None

        self.settings_title_label = None
        self.settings_group = None
        self.label_save_to = None
        self.line_output = None
        self.btn_browse = None
        self.label_format = None
        self.combo_format = None
        self.label_quality = None
        self.spin_quality = None
        self.check_header = None
        self.check_timestamp = None
        self.label_cols = None
        self.spin_cols = None
        self.label_rows = None
        self.spin_rows = None
        self.label_width = None
        self.spin_width = None
        self.label_margin = None
        self.spin_margin = None

        self.status_label = None
        self.progress_bar = None
        self.btn_generate = None

        self.setMinimumSize(600, 560)
        self.resize(620, 600)
        self.init_ui()
        self.load_settings()
        self.retranslate_ui()

    def _make_section_title_font(self):
        font = QFont(self.font())
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() + 2)
        elif font.pixelSize() > 0:
            font.setPixelSize(font.pixelSize() + 2)
        return font

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        section_title_font = self._make_section_title_font()

        # 1. 文件列表区域（顶部左侧标题 + 右侧语言切换按钮）
        file_section = QVBoxLayout()
        file_section.setContentsMargins(0, 0, 0, 0)
        file_section.setSpacing(4)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        self.file_list_label = QLabel("")
        self.file_list_label.setFont(section_title_font)
        top_bar.addWidget(self.file_list_label, 0, Qt.AlignmentFlag.AlignBottom)
        top_bar.addStretch()
        self.btn_lang = QPushButton("")
        self.btn_lang.setFixedWidth(76)
        self.btn_lang.clicked.connect(self.toggle_lang)
        top_bar.addWidget(self.btn_lang)
        file_section.addLayout(top_bar)

        self.file_list_group = QGroupBox()
        fl_layout = QVBoxLayout(self.file_list_group)
        fl_layout.setContentsMargins(10, 10, 10, 10)
        fl_layout.setSpacing(8)

        self.file_list = DropListWidget()
        self.file_list.setMinimumHeight(150)
        fl_layout.addWidget(self.file_list, 1)

        list_btns = QHBoxLayout()
        list_btns.setSpacing(8)
        self.btn_add = QPushButton("")
        self.btn_add.clicked.connect(self.add_files)
        self.btn_remove = QPushButton("")
        self.btn_remove.clicked.connect(self.remove_files)
        self.btn_clear = QPushButton("")
        self.btn_clear.clicked.connect(self.file_list.clear)
        for btn in (self.btn_add, self.btn_remove, self.btn_clear):
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            list_btns.addWidget(btn, 1)
        fl_layout.addLayout(list_btns)

        file_section.addWidget(self.file_list_group, 1)
        main_layout.addLayout(file_section, 1)

        # 2. 输出设置区域（无分割线，严格按 4 行网格排布）
        settings_section = QVBoxLayout()
        settings_section.setContentsMargins(0, 0, 0, 0)
        settings_section.setSpacing(4)

        self.settings_title_label = QLabel("")
        self.settings_title_label.setFont(section_title_font)
        settings_section.addWidget(self.settings_title_label)

        self.settings_group = QGroupBox()
        grid = QGridLayout(self.settings_group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        label_align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        control_width = 104

        # 第 1 行：保存到: [ ... ] [...]
        self.label_save_to = QLabel("")
        self.label_save_to.setAlignment(label_align)
        self.line_output = QLineEdit()
        self.btn_browse = QPushButton("...")
        self.btn_browse.setFixedWidth(36)
        self.btn_browse.clicked.connect(self.browse_out)

        save_row = QHBoxLayout()
        save_row.setContentsMargins(0, 0, 0, 0)
        save_row.setSpacing(6)
        save_row.addWidget(self.line_output, 1)
        save_row.addWidget(self.btn_browse)

        grid.addWidget(self.label_save_to, 0, 0)
        grid.addLayout(save_row, 0, 1, 1, 4)

        # 第 2 行：保存格式: [ JPEG ▼ ]  质量: [ 90 ↕]%  [x] 显示文件信息  [x] 显示时间
        self.label_format = QLabel("")
        self.label_format.setAlignment(label_align)
        self.combo_format = QComboBox()
        self.combo_format.addItem("JPEG", "JPEG")
        self.combo_format.addItem("PNG", "PNG")
        self.combo_format.setFixedWidth(control_width)
        self.combo_format.currentIndexChanged.connect(self._update_quality_enabled)

        self.label_quality = QLabel("")
        self.label_quality.setContentsMargins(6, 0, 0, 0)
        self.spin_quality = QSpinBox()
        self.spin_quality.setRange(1, 100)
        self.spin_quality.setValue(90)
        self.spin_quality.setSuffix("%")
        self.spin_quality.setFixedWidth(74)

        self.check_header = QCheckBox("")
        self.check_header.setChecked(True)
        self.check_timestamp = QCheckBox("")
        self.check_timestamp.setChecked(True)

        format_options_row = QHBoxLayout()
        format_options_row.setContentsMargins(0, 0, 0, 0)
        format_options_row.setSpacing(6)
        format_options_row.addWidget(self.label_quality)
        format_options_row.addWidget(self.spin_quality)
        format_options_row.addSpacing(10)
        format_options_row.addWidget(self.check_header)
        format_options_row.addSpacing(8)
        format_options_row.addWidget(self.check_timestamp)
        format_options_row.addStretch()

        grid.addWidget(self.label_format, 1, 0)
        grid.addWidget(self.combo_format, 1, 1)
        grid.addLayout(format_options_row, 1, 2, 1, 3)

        # 第 3 行：横向数量: [ 4 ↕]  纵向数量: [ 4 ↕]
        self.label_cols = QLabel("")
        self.label_cols.setAlignment(label_align)
        self.spin_cols = QSpinBox()
        self.spin_cols.setRange(1, 20)
        self.spin_cols.setValue(4)
        self.spin_cols.setFixedWidth(control_width)

        self.label_rows = QLabel("")
        self.label_rows.setAlignment(label_align)
        self.label_rows.setContentsMargins(14, 0, 0, 0)
        self.spin_rows = QSpinBox()
        self.spin_rows.setRange(1, 20)
        self.spin_rows.setValue(4)
        self.spin_rows.setFixedWidth(control_width)

        grid.addWidget(self.label_cols, 2, 0)
        grid.addWidget(self.spin_cols, 2, 1)
        grid.addWidget(self.label_rows, 2, 2)
        grid.addWidget(self.spin_rows, 2, 3)

        # 第 4 行：横向尺寸: [ 1920 ↕]  边距: [ 10 ↕]
        self.label_width = QLabel("")
        self.label_width.setAlignment(label_align)
        self.spin_width = QSpinBox()
        self.spin_width.setRange(720, 7680)
        self.spin_width.setSingleStep(120)
        self.spin_width.setValue(1920)
        self.spin_width.setFixedWidth(control_width)

        self.label_margin = QLabel("")
        self.label_margin.setAlignment(label_align)
        self.label_margin.setContentsMargins(14, 0, 0, 0)
        self.spin_margin = QSpinBox()
        self.spin_margin.setRange(0, 100)
        self.spin_margin.setValue(10)
        self.spin_margin.setFixedWidth(control_width)

        grid.addWidget(self.label_width, 3, 0)
        grid.addWidget(self.spin_width, 3, 1)
        grid.addWidget(self.label_margin, 3, 2)
        grid.addWidget(self.spin_margin, 3, 3)

        grid.setColumnStretch(4, 1)

        settings_section.addWidget(self.settings_group)
        main_layout.addLayout(settings_section)

        # 3. 底部状态、进度条与「生成」按钮
        bottom_layout = QVBoxLayout()
        bottom_layout.setContentsMargins(0, 2, 0, 0)
        bottom_layout.setSpacing(6)

        self.status_label = QLabel("")
        self.status_label.setFont(section_title_font)
        bottom_layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        bottom_layout.addWidget(self.progress_bar)

        self.btn_generate = QPushButton("")
        self.btn_generate.setFixedHeight(42)
        self.btn_generate.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_generate.setStyleSheet(self.BTN_PRIMARY_STYLE)
        self.btn_generate.clicked.connect(self.on_generate_clicked)
        bottom_layout.addWidget(self.btn_generate)

        main_layout.addLayout(bottom_layout)

    def load_settings(self):
        self.line_output.setText(self.qsettings.value("output_dir", "", type=str))

        fmt = self.qsettings.value("output_format", "JPEG", type=str).upper()
        idx = self.combo_format.findData(fmt)
        self.combo_format.setCurrentIndex(idx if idx >= 0 else 0)
        self.spin_quality.setValue(self.qsettings.value("jpeg_quality", 90, type=int))

        self.spin_cols.setValue(self.qsettings.value("cols", 4, type=int))
        self.spin_rows.setValue(self.qsettings.value("rows", 4, type=int))
        self.spin_width.setValue(self.qsettings.value("width", 1920, type=int))
        self.spin_margin.setValue(self.qsettings.value("margin", 10, type=int))
        self.check_header.setChecked(self.qsettings.value("show_header", True, type=bool))
        self.check_timestamp.setChecked(self.qsettings.value("show_timestamp", True, type=bool))
        self._update_quality_enabled()

    def save_settings(self):
        self.qsettings.setValue("lang", self.lang)
        self.qsettings.setValue("output_dir", self.line_output.text().strip())
        self.qsettings.setValue("output_format", self.combo_format.currentData())
        self.qsettings.setValue("jpeg_quality", self.spin_quality.value())
        self.qsettings.setValue("cols", self.spin_cols.value())
        self.qsettings.setValue("rows", self.spin_rows.value())
        self.qsettings.setValue("width", self.spin_width.value())
        self.qsettings.setValue("margin", self.spin_margin.value())
        self.qsettings.setValue("show_header", self.check_header.isChecked())
        self.qsettings.setValue("show_timestamp", self.check_timestamp.isChecked())
        self.qsettings.sync()

    def _update_quality_enabled(self):
        is_jpeg = self.combo_format.currentData() == "JPEG"
        self.label_quality.setEnabled(is_jpeg)
        self.spin_quality.setEnabled(is_jpeg)

    def retranslate_ui(self):
        t = TRANSLATIONS[self.lang]
        self.setWindowTitle(t['window_title'])
        self.file_list_label.setText(t['file_list_group'])
        self.file_list.setToolTip(t['file_list_tooltip'])
        self.btn_add.setText(t['btn_add'])
        self.btn_remove.setText(t['btn_remove'])
        self.btn_clear.setText(t['btn_clear'])

        self.settings_title_label.setText(t['output_settings_group'])
        self.label_save_to.setText(t['save_to'])
        self.line_output.setPlaceholderText(t['save_to_placeholder'])
        self.btn_browse.setText(t['browse'])
        self.label_format.setText(t['save_format'])
        self.label_quality.setText(t['quality'])
        self.check_header.setText(t['show_header'])
        self.check_timestamp.setText(t['show_timestamp'])
        self.label_cols.setText(t['cols'])
        self.label_rows.setText(t['rows'])
        self.label_width.setText(t['width'])
        self.label_margin.setText(t['margin'])

        self.btn_lang.setText(t['lang_btn'])
        self._update_action_button_state()
        if not self.is_running:
            self.status_label.setText(t['status_ready'])

    def _update_action_button_state(self):
        t = TRANSLATIONS[self.lang]
        if self.is_stopping:
            self.btn_generate.setEnabled(False)
            self.btn_generate.setText(t['stopping'])
            self.btn_generate.setStyleSheet(self.BTN_DISABLED_STYLE)
        elif self.is_running:
            self.btn_generate.setEnabled(True)
            self.btn_generate.setText(t['btn_stop'])
            self.btn_generate.setStyleSheet(self.BTN_STOP_STYLE)
        else:
            self.btn_generate.setEnabled(True)
            self.btn_generate.setText(t['btn_generate'])
            self.btn_generate.setStyleSheet(self.BTN_PRIMARY_STYLE)

    def toggle_lang(self):
        self.lang = 'en' if self.lang == 'zh' else 'zh'
        self.save_settings()
        self.retranslate_ui()

    def add_files(self):
        t = TRANSLATIONS[self.lang]
        ext_filter = " ".join(f"*{e}" for e in VALID_VIDEO_EXTS)
        fs, _ = QFileDialog.getOpenFileNames(
            self, t['btn_add'], "", f"Videos ({ext_filter})"
        )
        if fs:
            self.file_list.add_unique_paths(fs)

    def remove_files(self):
        for item in self.file_list.selectedItems():
            self.file_list.takeItem(self.file_list.row(item))

    def browse_out(self):
        t = TRANSLATIONS[self.lang]
        current = self.line_output.text().strip()
        d = QFileDialog.getExistingDirectory(self, t['save_to_dialog_title'], current)
        if d:
            self.line_output.setText(d)

    def on_generate_clicked(self):
        if self.is_running:
            self.stop_task()
        else:
            self.start()

    def start(self):
        v_paths = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        if not v_paths:
            QMessageBox.warning(
                self,
                TRANSLATIONS[self.lang]['msg_error_title'],
                TRANSLATIONS[self.lang]['msg_no_files'],
            )
            return

        self.save_settings()
        self.progress_bar.setValue(0)
        self.set_running_state(True)

        self.worker = Worker(
            v_paths,
            {
                'cols': self.spin_cols.value(),
                'rows': self.spin_rows.value(),
                'width': self.spin_width.value(),
                'margin': self.spin_margin.value(),
                'show_header': self.check_header.isChecked(),
                'show_timestamp': self.check_timestamp.isChecked(),
                'output_dir': self.line_output.text().strip(),
                'output_format': self.combo_format.currentData(),
                'quality': self.spin_quality.value(),
                'font_family': self.font_family,
                'lang': self.lang,
            },
        )
        self.worker.progress.connect(self.update_p)
        self.worker.finished.connect(self.done)
        self.worker.cancelled.connect(self.on_cancelled)
        self.worker.error.connect(self.err)
        self.worker.start()

    def stop_task(self):
        if self.worker and self.worker.isRunning():
            self.is_stopping = True
            self._update_action_button_state()
            self.status_label.setText(TRANSLATIONS[self.lang]['stopping'])
            self.worker.requestInterruption()

    def set_running_state(self, running):
        self.is_running = running
        self.is_stopping = False
        controls_enabled = not running
        self.file_list.setEnabled(controls_enabled)
        self.btn_add.setEnabled(controls_enabled)
        self.btn_remove.setEnabled(controls_enabled)
        self.btn_clear.setEnabled(controls_enabled)
        self.btn_lang.setEnabled(controls_enabled)
        self.settings_group.setEnabled(controls_enabled)
        self._update_action_button_state()

    @Slot(int, str)
    def update_p(self, v, m):
        self.progress_bar.setValue(v)
        self.status_label.setText(m)

    @Slot(str)
    def done(self, c):
        t = TRANSLATIONS[self.lang]
        self.set_running_state(False)
        self.progress_bar.setValue(100)
        self.status_label.setText(t['status_done'])
        QMessageBox.information(self, t['status_done'], t['msg_success'].format(c))

    @Slot(int, int)
    def on_cancelled(self, completed, total):
        t = TRANSLATIONS[self.lang]
        self.set_running_state(False)
        self.status_label.setText(t['status_cancelled'])
        QMessageBox.information(
            self, t['status_cancelled'], t['msg_cancelled'].format(completed, total)
        )

    @Slot(str)
    def err(self, e):
        t = TRANSLATIONS[self.lang]
        self.set_running_state(False)
        self.status_label.setText(t['status_error'])
        QMessageBox.critical(self, t['msg_error_title'], t['msg_error_content'].format(e))

    def closeEvent(self, event):
        self.save_settings()
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait(3000)
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = VeetgemApp()
    w.show()
    sys.exit(app.exec())
