# Gera dist/Solta/Solta.exe: pyinstaller solta.spec
FORA = ["onnxruntime", "networkx", "tkinter", "unittest", "PySide6.QtNetwork"]  # vêm com as bibliotecas, mas o app não usa

a = Analysis(["solta.py"], datas=[("seta.svg", "."), ("LICENSE", ".")], excludes=FORA)
# o vídeo passa pelo FFmpeg do computador, não pelo do OpenCV
a.binaries = [b for b in a.binaries if "opencv_videoio_ffmpeg" not in b[0]]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Solta", console=False, icon="solta.ico")
COLLECT(exe, a.binaries, a.datas, name="Solta")
