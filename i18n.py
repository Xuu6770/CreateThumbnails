import os
from PySide6.QtCore import QLocale

# 语言翻译字典
TRANSLATIONS = {
    'zh': {
        'window_title': "Veetgem - 视频网格预览图生成器",
        'file_list_group': "文件列表",
        'file_list_tooltip': "拖拽视频文件或文件夹到此处",
        'btn_add': "添加视频",
        'btn_remove': "移除选中",
        'btn_clear': "清空列表",
        'output_settings_group': "输出设置",
        'save_to': "保存到:",
        'save_to_placeholder': "留空即默认输出至影片所在文件夹并与影片文件同名",
        'save_to_dialog_title': "选择输出文件夹",
        'browse': "...",
        'save_format': "保存格式:",
        'quality': "质量:",
        'concurrent_extract': "并发抽帧",
        'concurrent_tooltip': "开启后同时使用最多 4 个线程并行提取视频帧以提升速度",
        'margin': "帧间距:",
        'size_unit': "文件大小计算方式:",
        'size_unit_binary': "二进制",
        'size_unit_decimal': "十进制",
        'size_unit_tooltip': "二进制按 1024 换算（Windows / 主流网盘）；十进制按 1000 换算（macOS 访达）",
        'show_header': "显示文件信息",
        'show_timestamp': "显示时间",
        'cols': "横向数量:",
        'rows': "纵向数量:",
        'width': "横向尺寸:",
        'btn_generate': "生成",
        'btn_stop': "停止",
        'stopping': "正在停止...",
        'status_ready': "就绪",
        'status_done': "处理完成",
        'status_partial': "处理完成（部分失败）",
        'status_cancelled': "已停止",
        'status_error': "出现错误",
        'status_extracting': "正在提取第 {}/{} 张截图",
        'status_compositing': "正在生成预览图...",
        'msg_no_files': "请先添加视频文件！",
        'msg_success': "成功处理 {} 个视频！",
        'msg_partial_summary': "成功处理 {} 个视频，失败 {} 个：\n\n{}",
        'msg_all_failed': "全部 {} 个视频处理失败：\n\n{}",
        'msg_cancelled': "任务已停止，已完成 {}/{} 个视频。",
        'msg_cancelled_with_fail': "任务已停止，已完成 {}/{} 个视频，失败 {} 个：\n\n{}",
        'msg_error_title': "错误",
        'msg_error_content': "处理过程中出现错误:\n{}",
        'lang_btn': "English",
    },
    'en': {
        'window_title': "Veetgem - Video Thumbnail Grid Maker",
        'file_list_group': "File List",
        'file_list_tooltip': "Drag video files or folders here",
        'btn_add': "Add Videos",
        'btn_remove': "Remove Selected",
        'btn_clear': "Clear List",
        'output_settings_group': "Output Settings",
        'save_to': "Save to:",
        'save_to_placeholder': "Leave blank to save next to source video with same name",
        'save_to_dialog_title': "Select Output Folder",
        'browse': "...",
        'save_format': "Format:",
        'quality': "Quality:",
        'concurrent_extract': "Parallel Extract",
        'concurrent_tooltip': "Extract video frames concurrently (up to 4 workers) for faster processing",
        'margin': "Spacing:",
        'size_unit': "Size Unit:",
        'size_unit_binary': "Binary",
        'size_unit_decimal': "Decimal",
        'size_unit_tooltip': "Binary uses base 1024 (Windows / cloud drives); Decimal uses base 1000 (macOS Finder)",
        'show_header': "Show File Info",
        'show_timestamp': "Show Time",
        'cols': "Columns:",
        'rows': "Rows:",
        'width': "Width:",
        'btn_generate': "Generate",
        'btn_stop': "Stop",
        'stopping': "Stopping...",
        'status_ready': "Ready",
        'status_done': "Finished",
        'status_partial': "Finished with errors",
        'status_cancelled': "Stopped",
        'status_error': "Error occurred",
        'status_extracting': "Extracting {}/{}",
        'status_compositing': "Generating preview...",
        'msg_no_files': "Please add video files first!",
        'msg_success': "Successfully processed {} video(s)!",
        'msg_partial_summary': "Succeeded: {}, Failed: {}\n\n{}",
        'msg_all_failed': "All {} video(s) failed:\n\n{}",
        'msg_cancelled': "Stopped. Completed {}/{} video(s).",
        'msg_cancelled_with_fail': "Stopped. Completed {}/{} video(s), Failed: {}\n\n{}",
        'msg_error_title': "Error",
        'msg_error_content': "An error occurred during processing:\n{}",
        'lang_btn': "中文",
    }
}


def detect_system_lang():
    """多级激进检测系统显示语言"""
    # 1. 尝试 Qt 标准 API
    loc = QLocale.system()
    if loc.language() == QLocale.Language.Chinese:
        return 'zh'
    if any('zh' in l.lower() for l in loc.uiLanguages()):
        return 'zh'

    # 2. 尝试系统环境变量 (针对 IDE 终端或特殊环境)
    for env_var in ['LANG', 'LANGUAGE', 'LC_ALL', 'LC_MESSAGES']:
        if 'zh' in os.environ.get(env_var, '').lower():
            return 'zh'

    # 3. 兜底方案：尝试通过 macOS defaults 命令识别
    try:
        import subprocess
        res = subprocess.run(['defaults', 'read', '-g', 'AppleLanguages'],
                             capture_output=True, text=True, timeout=1)
        if 'zh' in res.stdout.lower():
            return 'zh'
    except Exception:
        pass

    return 'en'
