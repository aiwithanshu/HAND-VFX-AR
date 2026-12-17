"""Hand VFX AR - real-time webcam hand tracking visual effects."""

from __future__ import annotations

import math
import random
import sys
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

import cv2
import mediapipe as mp
import numpy as np


WINDOW_NAME = "Hand VFX AR"
CAMERA_INDEX = 0
FRAME_WIDTH = 960
FRAME_HEIGHT = 540
MAX_PARTICLES = 260
PARTICLE_SPAWN_RATE = 3
ORANGE = (30, 130, 255)
YELLOW = (80, 225, 255)
CYAN = (255, 215, 90)
WHITE = (235, 250, 255)
FIRE_RED = (0, 45, 205)
FIRE_ORANGE = (0, 105, 255)
FIRE_GOLD = (0, 190, 255)
FIRE_HOT = (110, 235, 255)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: int
    max_life: int
    radius: int
    color: Tuple[int, int, int]


class MagicEffects:
    """Owns the animated particles and draws the hand's visual effects."""

    def __init__(self) -> None:
        self.particles: List[Particle] = []
        self.rng = random.Random()
        self.started_at = time.monotonic()
        self.smoothed_points: Dict[str, List[Tuple[int, int]]] = {}
        self.palm_energy: Dict[str, float] = {}

    def smooth_points(
        self, hand_id: str, points: List[Tuple[int, int]], smoothing: float = 0.62
    ) -> List[Tuple[int, int]]:
        previous = self.smoothed_points.get(hand_id)
        if previous is None:
            self.smoothed_points[hand_id] = points
            return points
        smoothed = [
            (
                int(old_x * (1.0 - smoothing) + x * smoothing),
                int(old_y * (1.0 - smoothing) + y * smoothing),
            )
            for (old_x, old_y), (x, y) in zip(previous, points)
        ]
        self.smoothed_points[hand_id] = smoothed
        return smoothed

    def update_palm_energy(self, hand_id: str, is_open: bool) -> float:
        energy = self.palm_energy.get(hand_id, 0.0)
        target = 1.0 if is_open else 0.0
        energy += (target - energy) * 0.22
        self.palm_energy[hand_id] = energy
        return energy

    def add_particles(self, point: Tuple[int, int], count: int, energetic: bool) -> None:
        if len(self.particles) >= MAX_PARTICLES:
            return
        x, y = point
        for _ in range(min(count, MAX_PARTICLES - len(self.particles))):
            angle = self.rng.uniform(-math.pi * 0.82, -math.pi * 0.18)
            speed = self.rng.uniform(1.1, 5.2 if energetic else 3.3)
            life = self.rng.randint(22, 52)
            self.particles.append(
                Particle(
                    x + self.rng.uniform(-10, 10),
                    y + self.rng.uniform(-8, 8),
                    math.cos(angle) * speed,
                    math.sin(angle) * speed,
                    life,
                    life,
                    self.rng.randint(2, 7),
                    self.rng.choice((FIRE_RED, FIRE_ORANGE, ORANGE, FIRE_GOLD, YELLOW)),
                )
            )

    def draw_particles(self, frame: np.ndarray, glow: np.ndarray) -> None:
        alive: List[Particle] = []
        for particle in self.particles:
            particle.x += particle.vx
            particle.y += particle.vy
            particle.vy -= 0.045
            particle.vx *= 0.975
            particle.life -= 1
            if particle.life <= 0:
                continue
            alive.append(particle)
            x, y = int(particle.x), int(particle.y)
            if not (0 <= x < frame.shape[1] and 0 <= y < frame.shape[0]):
                continue
            fade = particle.life / particle.max_life
            radius = max(1, int(particle.radius * fade))
            cv2.circle(glow, (x, y), radius * 4, particle.color, -1, cv2.LINE_AA)
            cv2.circle(frame, (x, y), radius, particle.color, -1, cv2.LINE_AA)
            if particle.life % 3 == 0:
                tail = (int(x - particle.vx * 3), int(y - particle.vy * 3))
                cv2.line(glow, (x, y), tail, FIRE_GOLD, 1, cv2.LINE_AA)
        self.particles = alive

    @staticmethod
    def palm_center(points: List[Tuple[int, int]]) -> Tuple[int, int]:
        palm = points[0:5] + points[17:21]
        return (
            int(sum(point[0] for point in palm) / len(palm)),
            int(sum(point[1] for point in palm) / len(palm)),
        )

    def draw_magic_circle(
        self,
        frame: np.ndarray,
        glow: np.ndarray,
        center: Tuple[int, int],
        hand_size: float,
        energy: float,
    ) -> None:
        height, width = frame.shape[:2]
        radius = int(np.clip(max(110, hand_size * 1.2), 110, min(width, height) * 0.33))
        angle = time.monotonic() - self.started_at
        cx, cy = center
        pulse = 1.0 + 0.028 * math.sin(angle * 2.8)
        alpha = min(1.0, max(0.0, energy))

        def warm(color: Tuple[int, int, int]) -> Tuple[int, int, int]:
            return tuple(int(channel * alpha) for channel in color)

        ring_angles = np.linspace(0.0, math.tau, 72, endpoint=False)
        ring_cos = np.cos(ring_angles)
        ring_sin = np.sin(ring_angles)
        ring_contours = [
            np.column_stack(
                (
                    cx + ring_cos * radius * scale * pulse,
                    cy + ring_sin * radius * scale * pulse,
                )
            ).astype(np.int32)
            for scale in (1.0, 0.86, 0.58)
        ]

        indices = np.arange(64)
        theta = angle * np.where(indices % 2, 0.38, -0.24) + indices * (math.tau / 64)
        start_radius = radius * np.where(indices % 4 == 0, 0.84, 0.91)
        end_radius = radius * np.where(indices % 4 == 0, pulse, 0.96)
        starts = np.column_stack((cx + np.cos(theta) * start_radius, cy + np.sin(theta) * start_radius))
        ends = np.column_stack((cx + np.cos(theta) * end_radius, cy + np.sin(theta) * end_radius))
        ticks = np.rint(np.stack((starts, ends), axis=1)).astype(np.int32)

        orbit_rings = []
        orbit_nodes = []
        node_angles = np.arange(8) * (math.tau / 8)
        node_offsets = np.column_stack((np.cos(node_angles), np.sin(node_angles))) * 4
        for scale, count, spin in ((0.72, 12, 0.72), (0.48, 8, -1.05)):
            ring_radius = int(radius * scale)
            phase = angle * spin
            orbit_angles = phase + np.arange(count) * (math.tau / count)
            ring_points = np.column_stack(
                (cx + np.cos(orbit_angles) * ring_radius, cy + np.sin(orbit_angles) * ring_radius)
            ).astype(np.int32)
            orbit_rings.append(ring_points)
            node_polygons = np.rint(ring_points[:, None, :] + node_offsets[None, :, :]).astype(
                np.int32
            )
            orbit_nodes.extend(node_polygons)

        inner_radius = int(radius * 0.31)
        star_angles = angle * 0.9 + np.arange(12) * (math.tau / 12)
        star_radii = np.where(np.arange(12) % 2 == 0, inner_radius, inner_radius * 0.52)
        star = np.column_stack(
            (cx + np.cos(star_angles) * star_radii, cy + np.sin(star_angles) * star_radii)
        ).astype(np.int32)
        ring_paths = ring_contours + orbit_rings
        cv2.polylines(glow, ring_paths, True, warm(FIRE_ORANGE), 4, cv2.LINE_AA)
        cv2.polylines(frame, ring_paths + [star], True, warm(FIRE_GOLD), 1, cv2.LINE_AA)
        cv2.polylines(frame, list(ticks), False, warm(FIRE_GOLD), 1, cv2.LINE_AA)
        cv2.fillPoly(glow, orbit_nodes, warm(FIRE_ORANGE), cv2.LINE_AA)

    @staticmethod
    def draw_fire(
        frame: np.ndarray,
        glow: np.ndarray,
        points: List[Tuple[int, int]],
        phase: float,
        strength: float = 1.0,
    ) -> None:
        strength = min(1.0, max(0.0, strength))

        def scaled(color: Tuple[int, int, int]) -> Tuple[int, int, int]:
            return tuple(int(channel * strength) for channel in color)

        finger_pairs = ((4, 3), (8, 6), (12, 10), (16, 14), (20, 18))
        flames = []
        cores = []
        for index, (tip_index, joint_index) in enumerate(finger_pairs):
            tip = np.asarray(points[tip_index], dtype=np.float32)
            joint = np.asarray(points[joint_index], dtype=np.float32)
            direction = tip - joint
            length = float(np.linalg.norm(direction))
            if length < 1:
                continue
            direction /= length
            perpendicular = np.asarray((-direction[1], direction[0]))
            flame_length = max(16.0, length * (0.72 + 0.12 * math.sin(phase * 7 + index)))
            flame_width = max(4.0, length * 0.12) * strength
            base = tip - direction * 2
            flicker = math.sin(phase * 11 + index * 2.4) * flame_width * 0.45
            flame = np.asarray(
                [
                    base - perpendicular * flame_width,
                    base + direction * flame_length * 0.28 - perpendicular * flame_width * 0.72,
                    base + direction * flame_length * 0.55 + perpendicular * (flicker + flame_width * 0.46),
                    base + direction * flame_length + perpendicular * flicker * 0.2,
                    base + direction * flame_length * 0.52 + perpendicular * (flicker - flame_width * 0.40),
                    base + direction * flame_length * 0.22 + perpendicular * flame_width * 0.68,
                    base + perpendicular * flame_width,
                ],
                dtype=np.int32,
            )
            flames.append(flame)

            core = np.asarray(
                [
                    base - perpendicular * flame_width * 0.36,
                    base + direction * flame_length * 0.34 - perpendicular * flame_width * 0.2,
                    base + direction * flame_length * 0.72 + perpendicular * flicker * 0.12,
                    base + direction * flame_length * 0.30 + perpendicular * flame_width * 0.22,
                ],
                dtype=np.int32,
            )
            cores.append(core)

        cv2.fillPoly(glow, flames, scaled(FIRE_ORANGE), cv2.LINE_AA)
        cv2.polylines(frame, flames, True, scaled(FIRE_GOLD), 1, cv2.LINE_AA)
        cv2.fillPoly(frame, cores, scaled(FIRE_GOLD), cv2.LINE_AA)

        mesh_triangles = (
            (0, 5, 9),
            (0, 9, 13),
            (0, 13, 17),
            (5, 9, 13),
            (9, 13, 17),
            (5, 9, 8),
            (9, 13, 12),
            (13, 17, 16),
        )
        mesh = [
            np.asarray([points[point] for point in triangle], dtype=np.int32)
            for triangle in mesh_triangles
        ]
        cv2.polylines(glow, mesh, True, scaled(FIRE_ORANGE), 3, cv2.LINE_AA)
        cv2.polylines(frame, mesh, True, scaled(FIRE_GOLD), 1, cv2.LINE_AA)

    @staticmethod
    def draw_electric_sparks(
        frame: np.ndarray, glow: np.ndarray, points: List[Tuple[int, int]], phase: float
    ) -> None:
        for index in (8, 12, 16, 20):
            x, y = points[index]
            seed = int(phase * 11 + index * 71)
            rng = random.Random(seed)
            previous = (x, y)
            for _ in range(4):
                end = (
                    previous[0] + rng.randint(-14, 14),
                    previous[1] + rng.randint(-18, 18),
                )
                cv2.line(glow, previous, end, FIRE_ORANGE, 5, cv2.LINE_AA)
                cv2.line(frame, previous, end, FIRE_HOT, 1, cv2.LINE_AA)
                previous = end


def recognize_gesture(points: List[Tuple[int, int]], frame_shape: Tuple[int, ...]) -> str:
    """Classify a few reliable, easy-to-perform hand poses."""
    height, width = frame_shape[:2]
    diagonal = math.hypot(width, height)
    thumb_index_distance = math.dist(points[4], points[8]) / diagonal
    if thumb_index_distance < 0.055:
        return "PINCH"

    finger_up = [
        points[tip][1] < points[pip][1] - 8
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))
    ]
    if all(finger_up):
        return "OPEN PALM"
    if finger_up[0] and finger_up[1] and not finger_up[2] and not finger_up[3]:
        return "PEACE"
    if not any(finger_up):
        return "FIST"
    return "HAND TRACKED"


def draw_hud(frame: np.ndarray, gesture: str, fps: float, hand_count: int) -> None:
    overlay = frame.copy()
    cv2.rectangle(overlay, (14, 14), (332, 122), (12, 18, 30), -1)
    cv2.addWeighted(overlay, 0.70, frame, 0.30, 0, frame)
    cv2.putText(frame, "HAND VFX AR", (28, 43), cv2.FONT_HERSHEY_DUPLEX, 0.78, WHITE, 1, cv2.LINE_AA)
    cv2.putText(frame, "GESTURE: " + gesture, (28, 73), cv2.FONT_HERSHEY_SIMPLEX, 0.58, YELLOW, 1, cv2.LINE_AA)
    cv2.putText(frame, "HANDS: {}   FPS: {:.0f}".format(hand_count, fps), (28, 99), cv2.FONT_HERSHEY_SIMPLEX, 0.48, CYAN, 1, cv2.LINE_AA)
    cv2.putText(frame, "F: fullscreen   |   Q / ESC: quit   |   R: reset effects", (18, frame.shape[0] - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.48, WHITE, 1, cv2.LINE_AA)


def run() -> int:
    camera = cv2.VideoCapture(CAMERA_INDEX)
    if not camera.isOpened():
        print(
            "Could not open your webcam. Check camera permissions, close other camera apps, "
            "or change CAMERA_INDEX near the top of main.py.",
            file=sys.stderr,
        )
        return 1

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    windowed_size = (FRAME_WIDTH, FRAME_HEIGHT)
    effects = MagicEffects()
    mp_hands = mp.solutions.hands
    drawing_utils = mp.solutions.drawing_utils
    landmark_style = drawing_utils.DrawingSpec(color=FIRE_HOT, thickness=2, circle_radius=2)
    connection_style = drawing_utils.DrawingSpec(color=FIRE_GOLD, thickness=2)
    previous_time = time.monotonic()
    fps = 0.0
    gesture_text = "SHOW YOUR HAND"
    is_fullscreen = False

    try:
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, *windowed_size)
        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=0,
            min_detection_confidence=0.60,
            min_tracking_confidence=0.55,
        ) as hands:
            while True:
                ok, frame = camera.read()
                if not ok:
                    print("Webcam frame could not be read. Check the camera connection.", file=sys.stderr)
                    return 1

                frame = cv2.flip(frame, 1)
                frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT), interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                result = hands.process(rgb)
                rgb.flags.writeable = True
                glow = np.zeros_like(frame)
                gesture_text = "SHOW YOUR HAND"
                hand_count = 0

                if result.multi_hand_landmarks:
                    hand_count = len(result.multi_hand_landmarks)
                    handedness_results = result.multi_handedness or []
                    for hand_index, hand_landmarks in enumerate(result.multi_hand_landmarks):
                        hand_id = "hand-{}".format(hand_index)
                        if hand_index < len(handedness_results):
                            classifications = handedness_results[hand_index].classification
                            if classifications:
                                hand_id = classifications[0].label
                        points = [
                            (int(landmark.x * FRAME_WIDTH), int(landmark.y * FRAME_HEIGHT))
                            for landmark in hand_landmarks.landmark
                        ]
                        points = effects.smooth_points(hand_id, points)
                        gesture = recognize_gesture(points, frame.shape)
                        gesture_text = gesture
                        center = effects.palm_center(points)
                        hand_size = math.dist(points[0], points[9])
                        palm_energy = effects.update_palm_energy(hand_id, gesture == "OPEN PALM")
                        fire_strength = max(
                            palm_energy, 0.68 if gesture == "HAND TRACKED" else 0.0
                        )

                        if palm_energy > 0.025:
                            effects.draw_magic_circle(
                                frame, glow, center, hand_size, palm_energy
                            )
                        if fire_strength > 0.025:
                            effects.draw_fire(
                                frame, glow, points, time.monotonic(), fire_strength
                            )

                        drawing_utils.draw_landmarks(
                            frame,
                            hand_landmarks,
                            mp_hands.HAND_CONNECTIONS,
                            landmark_style,
                            connection_style,
                        )

                        if gesture == "OPEN PALM":
                            if palm_energy > 0.30:
                                effects.add_particles(center, 1, energetic=True)
                                for tip_index in (4, 12, 20):
                                    effects.add_particles(points[tip_index], 1, energetic=True)
                        elif gesture == "HAND TRACKED":
                            effects.add_particles(points[0], PARTICLE_SPAWN_RATE, energetic=True)
                        elif gesture == "PEACE":
                            effects.draw_electric_sparks(frame, glow, points, time.monotonic())
                            effects.add_particles(points[8], 2, energetic=False)
                        elif gesture == "PINCH":
                            pinch_center = (
                                (points[4][0] + points[8][0]) // 2,
                                (points[4][1] + points[8][1]) // 2,
                            )
                            cv2.circle(glow, pinch_center, 42, FIRE_ORANGE, -1, cv2.LINE_AA)
                            cv2.circle(frame, pinch_center, 15, FIRE_HOT, 2, cv2.LINE_AA)
                            cv2.circle(frame, pinch_center, 6, FIRE_GOLD, -1, cv2.LINE_AA)
                            effects.add_particles(pinch_center, 3, energetic=False)
                        elif gesture == "FIST":
                            cv2.circle(glow, center, 72, FIRE_ORANGE, 2, cv2.LINE_AA)
                            cv2.circle(frame, center, 34, FIRE_GOLD, 2, cv2.LINE_AA)
                            effects.add_particles(center, 1, energetic=False)

                effects.draw_particles(frame, glow)
                glow_small = cv2.resize(
                    glow,
                    (FRAME_WIDTH // 4, FRAME_HEIGHT // 4),
                    interpolation=cv2.INTER_AREA,
                )
                blurred_small = cv2.GaussianBlur(
                    glow_small, (0, 0), sigmaX=2.5, sigmaY=2.5
                )
                blurred = cv2.resize(
                    blurred_small,
                    (FRAME_WIDTH, FRAME_HEIGHT),
                    interpolation=cv2.INTER_LINEAR,
                )
                frame = cv2.addWeighted(frame, 1.0, blurred, 0.72, 0)
                frame = cv2.addWeighted(frame, 1.0, glow, 0.46, 0)

                now = time.monotonic()
                elapsed = now - previous_time
                if elapsed > 0:
                    instant_fps = 1.0 / elapsed
                    fps = instant_fps if fps == 0 else fps * 0.88 + instant_fps * 0.12
                previous_time = now
                draw_hud(frame, gesture_text, fps, hand_count)
                cv2.imshow(WINDOW_NAME, frame)

                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key in (ord("f"), ord("F")):
                    if is_fullscreen:
                        cv2.setWindowProperty(
                            WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL
                        )
                        cv2.resizeWindow(WINDOW_NAME, *windowed_size)
                        is_fullscreen = False
                    else:
                        cv2.setWindowProperty(
                            WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN
                        )
                        is_fullscreen = True
                if key == ord("r"):
                    effects.particles.clear()
    except KeyboardInterrupt:
        print("\nStopping hand tracking...")
    finally:
        camera.release()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
