#!/usr/bin/env python3
"""
frame_sender.py — Run this on the HOST (Raspberry Pi OS).

Captures rectified stereo frames and streams them over TCP to the
Docker container where the ROS 2 bridge publishes them to RTAB-Map.

USAGE:
    python scripts/frame_sender.py

REQUIRES:
    - Calibration file from stereo_vision_tutorial (stereo_params.npz)
    - picamera2 (pre-installed on Raspberry Pi OS)
"""

import cv2
import numpy as np
import socket
import struct
import time
import json
import os
import sys

# Add scripts dir to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stereo_capture import RectifiedStereoCapture

# Default calibration path — points to the sibling tutorial repo's output
DEFAULT_CALIB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", "stereo_vision_tutorial", "calibration_data", "stereo_params.npz"
)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Stream stereo frames to Docker")
    parser.add_argument(
        "--calib", default=DEFAULT_CALIB,
        help="Path to stereo_params.npz from stereo_vision_tutorial"
    )
    parser.add_argument("--port", type=int, default=9999, help="TCP port")
    args = parser.parse_args()

    # Resolve path
    calib_path = os.path.abspath(args.calib)

    print("=" * 60)
    print("  Stereo Frame Sender (HOST side)")
    print("=" * 60)
    print(f"  Calibration: {calib_path}")

    cap = RectifiedStereoCapture(calib_path)

    # Calibration data to send to the bridge
    P1 = cap.P1
    P2 = cap.P2
    h, w = cap.image_size

    calib_data = {
        'width': int(w),
        'height': int(h),
        'P1': P1.flatten().tolist(),
        'P2': P2.flatten().tolist(),
    }
    calib_bytes = json.dumps(calib_data).encode('utf-8')

    # TCP server — Docker container will connect
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('0.0.0.0', args.port))
    server.listen(1)
    print(f"  Waiting for Docker container to connect on port {args.port}...")

    conn, addr = server.accept()
    print(f"  ✓ Connected by {addr}")

    # Send calibration
    conn.sendall(struct.pack('>I', len(calib_bytes)))
    conn.sendall(calib_bytes)
    print(f"  ✓ Sent calibration data ({len(calib_bytes)} bytes)")

    frame_count = 0
    fps_time = time.time()

    try:
        while True:
            rect_l, rect_r = cap.read()

            # JPEG encode both images
            _, left_jpg = cv2.imencode('.jpg', rect_l, [cv2.IMWRITE_JPEG_QUALITY, 85])
            _, right_jpg = cv2.imencode('.jpg', rect_r, [cv2.IMWRITE_JPEG_QUALITY, 85])
            left_bytes = left_jpg.tobytes()
            right_bytes = right_jpg.tobytes()

            # Send: [left_size][right_size][left_data][right_data]
            header = struct.pack('>II', len(left_bytes), len(right_bytes))
            conn.sendall(header)
            conn.sendall(left_bytes)
            conn.sendall(right_bytes)

            frame_count += 1
            if time.time() - fps_time >= 2.0:
                fps = frame_count / (time.time() - fps_time)
                print(f"  Sending at {fps:.1f} FPS ({frame_count} frames)")
                frame_count = 0
                fps_time = time.time()

    except (BrokenPipeError, ConnectionResetError):
        print("  Docker container disconnected.")
    except KeyboardInterrupt:
        print("  Stopped by user.")
    finally:
        conn.close()
        server.close()
        cap.stop()
        print("  Done!")


if __name__ == '__main__':
    main()
