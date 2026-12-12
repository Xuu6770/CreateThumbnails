import os
import shutil
import subprocess
import sys


def _write_localized_display_names(app_path):
    """写入 macOS 本地化应用名称：中文系统显示“生成缩略图”，英文系统显示“Create Thumbnails”"""
    resources_dir = os.path.join(app_path, 'Contents', 'Resources')
    localizations = {
        'zh-Hans.lproj': '生成缩略图',
        'en.lproj': 'Create Thumbnails',
    }
    for lproj, display_name in localizations.items():
        lproj_dir = os.path.join(resources_dir, lproj)
        os.makedirs(lproj_dir, exist_ok=True)
        strings_path = os.path.join(lproj_dir, 'InfoPlist.strings')
        with open(strings_path, 'w', encoding='utf-8') as f:
            f.write(f'CFBundleDisplayName = "{display_name}";\n')
            f.write(f'CFBundleName = "{display_name}";\n')


def build():
    # 1. 寻找 ffmpeg 和 ffprobe 路径
    ffmpeg_path = shutil.which('ffmpeg')
    ffprobe_path = shutil.which('ffprobe')

    if not ffmpeg_path or not ffprobe_path:
        print("错误: 未在系统中找到 ffmpeg 或 ffprobe。请确保已安装。")
        sys.exit(1)

    print(f"找到 ffmpeg: {ffmpeg_path}")
    print(f"找到 ffprobe: {ffprobe_path}")

    # 2. 使用当前 Python 环境的 PyInstaller 基于 CreateThumbnails.spec 打包
    spec_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'CreateThumbnails.spec')
    cmd = [
        sys.executable,
        '-m',
        'PyInstaller',
        '--noconfirm',
        '--clean',
        spec_path,
    ]

    print("开始打包...")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"\n打包失败，PyInstaller 退出码: {result.returncode}")
        sys.exit(result.returncode)

    # 3. 检查打包结果、写入本地化名称并重新执行 ad-hoc 签名 (macOS .app)
    dist_path = os.path.join('dist', 'Create Thumbnails.app')
    if os.path.exists(dist_path):
        _write_localized_display_names(dist_path)
        sign_res = subprocess.run(
            ['codesign', '--force', '--sign', '-', dist_path],
            capture_output=True,
            text=True,
        )
        if sign_res.returncode != 0:
            print(f"警告: 重新签名失败: {sign_res.stderr.strip()}")
        print(f"\n打包成功! 你的软件位于: {os.path.abspath(dist_path)}")
        print("提示: 该 .app 已包含 ffmpeg、应用图标及中英文名称，版本号为 3.0.0。")
    else:
        print("\n打包过程中可能出现了问题，请检查 dist 文件夹。")
        sys.exit(1)


if __name__ == "__main__":
    build()
