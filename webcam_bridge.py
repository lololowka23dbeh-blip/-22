#!/usr/bin/env python3
"""Local webcam -> MediaPipe Pose -> 13-angle UDP packet for WebcamPoseForge."""

from __future__ import annotations

import argparse
import math
import socket
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

PORT = 43125
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)
MODEL_PATH = Path(__file__).resolve().parent / "models" / "pose_landmarker_lite.task"

# MediaPipe Pose landmark indices.
NOSE = 0
LEFT_EAR, RIGHT_EAR = 7, 8
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_ELBOW, RIGHT_ELBOW = 13, 14
LEFT_WRIST, RIGHT_WRIST = 15, 16
LEFT_HIP, RIGHT_HIP = 23, 24
LEFT_KNEE, RIGHT_KNEE = 25, 26

CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (24, 26), (26, 28),
]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def visible(points, index: int, threshold: float = 0.45) -> bool:
    point = points[index]
    return getattr(point, "visibility", 1.0) >= threshold


def angle_from_down(shoulder, elbow) -> float:
    """0 when arm points down, pi/2 when horizontal, pi when pointing up."""
    dx = abs(float(elbow.x) - float(shoulder.x))
    dy = float(elbow.y) - float(shoulder.y)
    return math.atan2(dx, dy)


def calculate_features(image_points, world_points):
    """Return 13 raw features, later zeroed against the user's neutral calibration pose."""
    # Knees are optional: head/torso/arms still work when the webcam sees only
    # the upper body. Leg tracking activates when both knees are in frame.
    required = [NOSE, LEFT_EAR, RIGHT_EAR, LEFT_SHOULDER, RIGHT_SHOULDER,
                LEFT_WRIST, RIGHT_WRIST, LEFT_HIP, RIGHT_HIP]
    if not all(visible(image_points, i) for i in required):
        return None

    nose = image_points[NOSE]
    le = image_points[LEFT_EAR]
    re = image_points[RIGHT_EAR]
    ls = image_points[LEFT_SHOULDER]
    rs = image_points[RIGHT_SHOULDER]
    lwrist = image_points[LEFT_WRIST]
    rwrist = image_points[RIGHT_WRIST]
    lh = image_points[LEFT_HIP]
    rh = image_points[RIGHT_HIP]
    has_legs = visible(image_points, LEFT_KNEE) and visible(image_points, RIGHT_KNEE)
    lk = image_points[LEFT_KNEE] if has_legs else None
    rk = image_points[RIGHT_KNEE] if has_legs else None

    # Head orientation estimated from nose displacement relative to the ears.
    ear_mid_x = (float(le.x) + float(re.x)) * 0.5
    ear_mid_y = (float(le.y) + float(re.y)) * 0.5
    ear_width = max(0.04, abs(float(re.x) - float(le.x)))
    head_yaw = (float(nose.x) - ear_mid_x) / ear_width
    head_pitch = (float(nose.y) - ear_mid_y) / ear_width

    # Upper torso orientation from 3-D shoulder/hip landmarks.
    wls = world_points[LEFT_SHOULDER]
    wrs = world_points[RIGHT_SHOULDER]
    wlh = world_points[LEFT_HIP]
    wrh = world_points[RIGHT_HIP]
    shoulder_dx = float(wrs.x) - float(wls.x)
    shoulder_dz = float(wrs.z) - float(wls.z)
    body_yaw = math.atan2(shoulder_dz, max(0.001, abs(shoulder_dx)))
    shoulder_z = (float(wls.z) + float(wrs.z)) * 0.5
    hip_z = (float(wlh.z) + float(wrh.z)) * 0.5
    shoulder_y = (float(wls.y) + float(wrs.y)) * 0.5
    hip_y = (float(wlh.y) + float(wrh.y)) * 0.5
    body_pitch = math.atan2(shoulder_z - hip_z, max(0.15, abs(shoulder_y - hip_y)))
    body_roll = math.atan2(float(rs.y) - float(ls.y), max(0.04, abs(float(rs.x) - float(ls.x))))

    # The vanilla Minecraft arm is one rigid model part, so use the wrist endpoint
    # to approximate the complete shoulder-to-hand direction.
    left_arm_raise = angle_from_down(ls, lwrist)
    right_arm_raise = angle_from_down(rs, rwrist)

    # Depth angles let arms/legs lean toward or away from the webcam.
    wlwr = world_points[LEFT_WRIST]
    wrwr = world_points[RIGHT_WRIST]
    left_arm_forward = math.atan2(float(wlwr.z) - float(wls.z), max(0.12, abs(float(wlwr.y) - float(wls.y))))
    right_arm_forward = math.atan2(float(wrwr.z) - float(wrs.z), max(0.12, abs(float(wrwr.y) - float(wrs.y))))

    if has_legs:
        wlk = world_points[LEFT_KNEE]
        wrk = world_points[RIGHT_KNEE]
        left_leg_forward = math.atan2(float(wlk.z) - float(wlh.z), max(0.12, abs(float(wlk.y) - float(wlh.y))))
        right_leg_forward = math.atan2(float(wrk.z) - float(wrh.z), max(0.12, abs(float(wrk.y) - float(wrh.y))))
        left_leg_side = math.atan2(float(lk.x) - float(lh.x), max(0.05, abs(float(lk.y) - float(lh.y))))
        right_leg_side = math.atan2(float(rk.x) - float(rh.x), max(0.05, abs(float(rk.y) - float(rh.y))))
    else:
        left_leg_forward = right_leg_forward = 0.0
        left_leg_side = right_leg_side = 0.0

    return np.array([
        head_yaw, head_pitch, body_yaw, body_pitch, body_roll,
        left_arm_raise, right_arm_raise, left_arm_forward, right_arm_forward,
        left_leg_forward, right_leg_forward, left_leg_side, right_leg_side,
    ], dtype=np.float32)


def mapped_angles(raw: np.ndarray, neutral: np.ndarray) -> list[float]:
    d = raw - neutral
    # Angle limits keep noisy landmarks from twisting the Minecraft model too far.
    values = [
        clamp(float(d[0]) * 1.35, -0.85, 0.85),  # head yaw
        clamp(float(d[1]) * 1.75, -0.60, 0.60),  # head pitch
        clamp(float(d[2]) * 1.20, -0.75, 0.75),  # body yaw
        clamp(float(d[3]) * 1.35, -0.50, 0.50),  # body pitch
        clamp(float(d[4]) * 1.10, -0.50, 0.50),  # body roll
        clamp(float(d[5]) * 1.20, -1.65, 1.65),  # left arm raise
        clamp(float(d[6]) * -1.20, -1.65, 1.65), # right arm raise (mirror sign)
        clamp(float(d[7]) * 1.40, -0.90, 0.90),  # left arm forward/back
        clamp(float(d[8]) * 1.40, -0.90, 0.90),  # right arm forward/back
        clamp(float(d[9]) * 1.50, -0.90, 0.90),  # left leg forward/back
        clamp(float(d[10]) * 1.50, -0.90, 0.90), # right leg forward/back
        clamp(float(d[11]) * 0.90, -0.65, 0.65), # left leg sideways
        clamp(float(d[12]) * -0.90, -0.65, 0.65),# right leg sideways
    ]
    return values


def ensure_model() -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > 100_000:
        return
    print("Downloading the official MediaPipe Pose Landmarker model (one time)...")
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    except Exception as exc:
        raise RuntimeError(
            "Could not download the MediaPipe model. Check your internet connection "
            f"and try again. Details: {exc}"
        ) from exc


def draw_skeleton(frame, points) -> None:
    height, width = frame.shape[:2]
    for a, b in CONNECTIONS:
        pa, pb = points[a], points[b]
        if getattr(pa, "visibility", 1.0) > 0.35 and getattr(pb, "visibility", 1.0) > 0.35:
            p1 = (int(pa.x * width), int(pa.y * height))
            p2 = (int(pb.x * width), int(pb.y * height))
            cv2.line(frame, p1, p2, (80, 220, 120), 2, cv2.LINE_AA)
    for point in points:
        if getattr(point, "visibility", 1.0) > 0.35:
            center = (int(point.x * width), int(point.y * height))
            cv2.circle(frame, center, 3, (40, 240, 255), -1, cv2.LINE_AA)


def main() -> int:
    parser = argparse.ArgumentParser(description="Send webcam body pose to Minecraft WebcamPoseForge.")
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0).")
    parser.add_argument("--port", type=int, default=PORT, help=f"Local UDP port (default: {PORT}).")
    parser.add_argument("--no-preview", action="store_true", help="Do not open the camera preview window.")
    args = parser.parse_args()

    ensure_model()
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        print(f"ERROR: Could not open camera index {args.camera}. Try --camera 1.", file=sys.stderr)
        return 2
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.50,
        min_pose_presence_confidence=0.50,
        min_tracking_confidence=0.50,
    )

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    target = ("127.0.0.1", args.port)
    calibration: list[np.ndarray] = []
    neutral = None
    smoothed = None

    print("Webcam bridge is running.")
    print("Stand where your upper body and preferably your legs are visible.")
    print("For the first second, face the camera and keep your arms relaxed to calibrate.")
    print("Press Q or ESC in the camera preview to stop. Camera frames stay on this PC.")

    try:
        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            while True:
                ok, frame = cap.read()
                if not ok:
                    print("Camera frame could not be read; stopping.", file=sys.stderr)
                    break

                # Mirrored preview feels natural; inference uses the same mirrored frame.
                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                timestamp_ms = int(time.monotonic_ns() // 1_000_000)
                result = landmarker.detect_for_video(mp_image, timestamp_ms)

                status = "No body detected - move into the camera view"
                if result.pose_landmarks and result.pose_world_landmarks:
                    image_points = result.pose_landmarks[0]
                    world_points = result.pose_world_landmarks[0]
                    draw_skeleton(frame, image_points)
                    features = calculate_features(image_points, world_points)
                    if features is not None:
                        if neutral is None:
                            calibration.append(features)
                            status = f"Calibrating - keep still: {len(calibration)}/35"
                            if len(calibration) >= 35:
                                neutral = np.mean(np.stack(calibration, axis=0), axis=0)
                                print("Calibration complete. Move your head, arms and legs!")
                        else:
                            angles = mapped_angles(features, neutral)
                            if smoothed is None:
                                smoothed = np.array(angles, dtype=np.float32)
                            else:
                                smoothed = smoothed * 0.68 + np.array(angles, dtype=np.float32) * 0.32
                            payload = ",".join(f"{float(v):.5f}" for v in smoothed)
                            udp.sendto(payload.encode("ascii"), target)
                            status = "TRACKING - pose sent to Minecraft"

                cv2.putText(frame, status, (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.58,
                            (40, 240, 255), 2, cv2.LINE_AA)
                cv2.putText(frame, "Q / ESC: quit", (12, frame.shape[0] - 14),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.48, (230, 230, 230), 1, cv2.LINE_AA)

                if not args.no_preview:
                    cv2.imshow("Webcam Pose -> Minecraft (local only)", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), 27):
                        break

    except KeyboardInterrupt:
        print("\nStopping webcam bridge...")
    finally:
        cap.release()
        udp.close()
        if not args.no_preview:
            cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
