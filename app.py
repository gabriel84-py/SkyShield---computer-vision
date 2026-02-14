import io
import time
import threading
import uvicorn

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from picamera2 import Picamera2
from PIL import Image

app = FastAPI()

# ----------------------
# Camera setup
# ----------------------
picam2 = Picamera2()
config = picam2.create_preview_configuration(
    main={"size": (1280, 720), "format": "RGB888"}
)
picam2.configure(config)
picam2.start()
time.sleep(2)

latest_frame = None
lock = threading.Lock()


# ----------------------
# Capture thread
# ----------------------
def capture_loop():
    global latest_frame

    while True:
        frame = picam2.capture_array()
        buf = io.BytesIO()
        img = Image.fromarray(frame)
        img.save(buf, format="JPEG", quality=80)

        with lock:
            latest_frame = buf.getvalue()

        time.sleep(0.03)  # ~30 fps


threading.Thread(target=capture_loop, daemon=True).start()


# ----------------------
# MJPEG stream endpoint
# ----------------------
def mjpeg_generator():
    while True:
        with lock:
            if latest_frame is None:
                continue
            frame = latest_frame

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame +
            b"\r\n"
        )

        time.sleep(0.03)


@app.get("/video")
def video_feed():
    return StreamingResponse(
        mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# ----------------------
# Simple webpage
# ----------------------
HTML_PAGE = """
<html>
<head>
<title>RPi Camera Stream</title>
</head>
<body>
<h1>Camera live</h1>
<img src="/video" width="800">
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


# ----------------------
# Start server
# ----------------------
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
