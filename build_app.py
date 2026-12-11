import os
import shutil
import subprocess
import sys


def build():
    # 1. 寻找 ffmpeg 和 ffprobe 路径
    ffmpeg_path = shutil.which('ffmpeg')
    ffprobe_path = shutil.which('ffprobe')

    if not ffmpeg_path or not ffprobe_path:
        print("错误: 未在系统中找到 ffmpeg 或 ffprobe。请确保已安装。")
        sys.exit(1)

    print(f"找到 ffmpeg: {ffmpeg_path}")
    print(f"找到 ffprobe: {ffprobe_path}")

    # 2. 使用当前 Python 环境的 PyInstaller 基于 Veetgem.spec 打包
    spec_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Veetgem.spec')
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

    # 3. 检查打包结果 (macOS .app)
    dist_path = os.path.join('dist', 'Veetgem.app')
    if os.path.exists(dist_path):
        print(f"\n打包成功! 你的软件位于: {os.path.abspath(dist_path)}")
        print("提示: 这个 .app 已经包含了 ffmpeg，版本号为 3.0。")
    else:
        print("\n打包过程中可能出现了问题，请检查 dist 文件夹。")
        sys.exit(1)


if __name__ == "__main__":
    build()
