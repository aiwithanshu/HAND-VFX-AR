# Hand VFX AR

A real-time webcam project that uses OpenCV, MediaPipe, and NumPy to track hands and create animated fire, sparks, particles, and rotating palm-centered magic circles. It works on Windows and macOS (including Apple silicon); Linux is also supported.

## What you can do

- **Open palm:** orange flame meshes, rising embers, and a compact rotating rune circle around each palm
- **Peace sign:** electric sparks
- **Pinch thumb and index finger:** a bright magic orb
- **Fist:** a compact energy shield
- Move your hand to move the effects. Tracking supports up to two hands.
- Press **F** to toggle fullscreen, **Q** or **Esc** to quit, and **R** to clear particles.

Effects are smoothed to follow each hand; rune circles scale with hand size and stay centered on each open palm.

## 1. Install Python

Use **Python 3.11 (64-bit)** for the easiest installation. MediaPipe's prebuilt packages do not support every Python release, so avoid Python 3.13 for this project.

- **Windows:** download Python 3.11 from [python.org/downloads](https://www.python.org/downloads/). During setup, check **Add python.exe to PATH** and install the Python launcher.
- **Mac:** download the macOS universal2 Python 3.11 installer from [python.org/downloads/macos](https://www.python.org/downloads/macos/). After installing, open Terminal and check `python3 --version`.

## 2. Install VS Code

Download and install [Visual Studio Code](https://code.visualstudio.com/). Open the Extensions panel and install **Python**, published by Microsoft.

## 3. Open this project

1. Extract the downloaded ZIP to a normal folder (do not run it from inside the ZIP preview).
2. In VS Code, choose **File → Open Folder...** and select the extracted `Hand-VFX-AR` folder.
3. Allow camera access when your operating system asks. If you do not see a prompt, enable camera access for VS Code/Terminal in your privacy settings.

## 4. Install dependencies and run

Open the project folder in VS Code, select **Terminal → New Terminal**, then use the commands for your computer. These commands create a local virtual environment, install dependencies, and start `main.py`.

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### macOS (Terminal)

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python main.py
```

If `python3` is not Python 3.11, use the installed versioned command, for example `python3.11`.

After the first setup, start the project again with `.\.venv\Scripts\python.exe main.py` on Windows or `./.venv/bin/python main.py` on Mac.

## 5. Select the Python interpreter in VS Code (optional)

Press **Ctrl+Shift+P** on Windows or **Cmd+Shift+P** on Mac, choose **Python: Select Interpreter**, and select the `.venv` interpreter in this folder.

## Export or create the complete project ZIP

To create or recreate a ZIP after making changes:

- **Windows:** right-click the project folder in File Explorer, choose **Compress to ZIP file** (or **Send to → Compressed (zipped) folder**), and name it `Hand-VFX-AR.zip`.
- **Mac:** in Finder, right-click the project folder and choose **Compress "Hand-VFX-AR"**.
- **PowerShell:** from the folder's parent directory, run:

```powershell
Compress-Archive -Path ".\Hand-VFX-AR\*" -DestinationPath ".\Hand-VFX-AR.zip" -Force
```

Do not include the `.venv` folder when sharing the project; it is large and platform-specific. Include `main.py`, `requirements.txt`, and `README.md`.

## Troubleshooting

- **Camera won't open:** close Zoom/Teams/other camera apps, allow camera access in Windows/macOS privacy settings, and try changing `CAMERA_INDEX = 0` in `main.py` to `1`.
- **No hand is detected:** improve lighting, show your full palm to the camera, and keep it about 30–80 cm away.
- **Dependency installation fails:** confirm you are using 64-bit Python 3.11, then remove the `.venv` folder and run the launcher again.
- **Window closes immediately:** launch from VS Code's terminal to read the error message.
- **Slow performance:** close GPU-heavy apps; tracking uses MediaPipe's lightweight model and processes a 960×540 image.

## Project files

- `main.py` — webcam capture, gesture recognition, and animated effects
- `requirements.txt` — Python package dependencies
- `README.md` — setup and usage guide
