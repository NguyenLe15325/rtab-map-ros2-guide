"""
stereo_capture.py — Minimal stereo camera capture + rectification for RTAB-Map.

This is a lightweight, self-contained module for the SLAM pipeline.
It reads calibration data produced by the stereo_vision_tutorial repo
and provides rectified stereo image pairs.

No dependency on stereo_vision_tutorial at runtime — only its
calibration output files are needed.
"""

import cv2
import numpy as np
import threading
import time
import os

DEFAULT_SIZE = (640, 480)


def init_cameras(size=DEFAULT_SIZE):
    """Initialize both CSI cameras via picamera2."""
    from picamera2 import Picamera2

    cam_left = Picamera2(0)
    cam_right = Picamera2(1)

    for cam, name in [(cam_left, "LEFT/cam0"), (cam_right, "RIGHT/cam1")]:
        config = cam.create_video_configuration(
            main={"size": size, "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()
        print(f"  ✓ {name} initialized at {size[0]}x{size[1]}")

    return cam_left, cam_right


def load_calibration(calib_path):
    """
    Load stereo calibration from .npz file.
    This file is produced by stereo_vision_tutorial/03_calibrate_stereo.py.

    Args:
        calib_path: Path to stereo_params.npz

    Returns:
        dict with keys: map_left_x, map_left_y, map_right_x, map_right_y,
                        P1, P2, Q, image_size, etc.
    """
    if not os.path.exists(calib_path):
        raise FileNotFoundError(
            f"Calibration file not found: {calib_path}\n"
            f"Run stereo_vision_tutorial scripts 01-03 first to generate it."
        )
    calib = np.load(calib_path)
    print(f"  ✓ Loaded calibration from {calib_path}")
    return calib


class RectifiedStereoCapture:
    """
    Threaded stereo camera capture with rectification.
    Provides rectified left/right image pairs ready for RTAB-Map.

    Usage:
        cap = RectifiedStereoCapture(calib_path="path/to/stereo_params.npz")
        left, right = cap.read()
        ...
        cap.stop()
    """

    def __init__(self, calib_path, size=DEFAULT_SIZE):
        self.calib = load_calibration(calib_path)
        self.cam_left, self.cam_right = init_cameras(size)

        # Pre-computed rectification maps
        self.map_lx = self.calib["map_left_x"]
        self.map_ly = self.calib["map_left_y"]
        self.map_rx = self.calib["map_right_x"]
        self.map_ry = self.calib["map_right_y"]

        self.frame_left = None
        self.frame_right = None
        self.lock = threading.Lock()
        self.running = True

        # Grab initial frames
        self.frame_left = self.cam_left.capture_array("main")
        self.frame_right = self.cam_right.capture_array("main")

        self.thread = threading.Thread(target=self._grab_loop, daemon=True)
        self.thread.start()
        time.sleep(0.5)

    def _grab_loop(self):
        while self.running:
            fl = self.cam_left.capture_array("main")
            fr = self.cam_right.capture_array("main")
            with self.lock:
                self.frame_left = fl
                self.frame_right = fr

    def read(self):
        """Get the latest rectified frame pair. Never blocks."""
        with self.lock:
            fl = self.frame_left.copy()
            fr = self.frame_right.copy()
        rect_l = cv2.remap(fl, self.map_lx, self.map_ly, cv2.INTER_LINEAR)
        rect_r = cv2.remap(fr, self.map_rx, self.map_ry, cv2.INTER_LINEAR)
        return rect_l, rect_r

    @property
    def image_size(self):
        """Returns (height, width) of rectified images."""
        return self.map_lx.shape[:2]

    @property
    def P1(self):
        return self.calib["P1"]

    @property
    def P2(self):
        return self.calib["P2"]

    def stop(self):
        self.running = False
        self.thread.join(timeout=2)
        self.cam_left.stop()
        self.cam_right.stop()
