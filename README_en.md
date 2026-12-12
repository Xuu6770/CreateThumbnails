<h1 align="center">Create Thumbnails</h1>

<p align="center">
    A video thumbnail grid generator powered by PySide6 and FFmpeg, making it easy to quickly preview video content and file attributes.
</p>

<p align="center">
    <a href="README_en.md">EN</a> | <a href="README.md">CN</a>
</p>

---

## 🚀 Features

- **Broad Video Format Support**: Supports mainstream and container formats such as `.mp4`, `.mkv`, `.ts`, `.m2ts`, etc.
- **Smart & Efficient Sampling**:
  - Evenly samples frames between 5% and 95% of the video to avoid common opening/closing black screens, titles, and credits.
  - Uses parallel frame extraction with up to 4 concurrent threads to reduce generation time.
- **Quick Video Info Overview**: Records the video's file size, resolution, duration, codecs, frame rate, and bitrate at the top of the output preview grid.
- **Flexible Output Settings**:
  - Supports outputting thumbnails in quality-adjustable JPEG or PNG format.
  - Saves to the source video's folder with the same filename by default, or to a specified output directory.
  - Supports customizing the number of frames, output thumbnail width, frame spacing, and file size calculation method.
  - Settings are persisted automatically, so there is no need to reconfigure on next launch.
- **Reliable Batch Processing & Modern UX**: Compact single-column vertical interface supporting drag-and-drop import of files and folders, with automatic Chinese/English detection and one-click switching.

---

## 📝 Usage

1. **Add Videos**: Drag video files or folders containing videos directly into **File List**, or click the **Add Videos** button to select files.
2. **Output Settings**: Adjust the save path, format, and other settings as needed; with default settings, you can click the **Generate** button directly.
3. **Generate**: Click the **Generate** button and wait for the progress bar to finish. If **Save to** is left blank, generated thumbnails will be saved directly to each video's source folder with the same filename.

---

## 🌅 Showcases

|                Generated Preview Grid                |
|:----------------------------------------------------:|
| ![GINTAMA Ep. 147](GINTAMA_147_preview.jpg)          |
|                 From "GINTAMA" Ep. 147               |

|       Application Screenshot       |
|:----------------------------------:|
| ![Application Screenshot](ui_en.png) |

---

## 🛠 Development Environment

- Requires FFmpeg.
- Install Python dependencies (PySide6 only):

```bash
pip3 install -r requirements.txt
```

- To package the application, install PyInstaller and run the build command:

```bash
.venv/bin/python build_app.py
```

- Run the application:

```bash
python3 main.py
```

---

## 📂 Project Structure

- `main.py`: Entry point responsible for main window UI layout, configuration persistence, and multi-threaded task scheduling.
- `i18n.py`: Chinese/English translation dictionary and automatic system language detection logic.
- `video_engine.py`: Video engine responsible for metadata parsing, lossless frame extraction, and subprocess termination control.
- `image_engine.py`: Image engine implementing pill header drawing, grid compositing, and image export.
- `assets/`: Application icon resources.
- `CreateThumbnails.spec` & `build_app.py`: PyInstaller packaging specification and automated build script.

---

## ⚠️ Notes

- **The code is AI-generated and may still have uncovered edge cases.**
- Development and packaging were primarily completed and verified on an Apple Silicon Mac; out-of-the-box compatibility on other operating systems is not guaranteed.
- Development mode depends directly on `ffmpeg` and `ffprobe` in the system PATH; the `.app` packaged via `build_app.py` bundles the binaries and requires no extra configuration.
