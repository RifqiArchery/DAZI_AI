"""Target selection and lock manager for DAZI AI.

The manager selects the closest visible person using shoulder width, then
keeps tracking that person using bounding-box position/size continuity.
It does not perform pose detection itself; PoseDetector supplies `people`.
"""
from __future__ import annotations

import time


class TargetLockManager:
    def __init__(self, settings=None):
        settings = settings or {}
        self.enabled = bool(settings.get("enabled", True))
        self.confirmation_frames = max(1, int(settings.get("confirmation_frames", 5)))
        self.lost_timeout = max(0.0, float(settings.get("lost_timeout", 3.0)))
        self.reacquire_target = bool(settings.get("reacquire_target", True))
        self.switch_target_when_locked = bool(
            settings.get("switch_target_when_locked", False)
        )
        self.min_shoulder_width = float(settings.get("min_shoulder_width_px", 20))
        self.center_tolerance = float(settings.get("center_tolerance", 0.22))
        self.size_tolerance = float(settings.get("size_tolerance", 0.65))
        self.iou_threshold = float(settings.get("iou_threshold", 0.05))

        self.state = "SEARCHING"
        self.target = None
        self.pending = None
        self.pending_frames = 0
        self.last_seen = None
        self.locked_at = None

        print("[TARGET] Target Lock Manager READY")

    @staticmethod
    def _center(person):
        if "center_x" in person and "center_y" in person:
            return float(person["center_x"]), float(person["center_y"])
        x1, y1, x2, y2 = person["bbox"]
        return (float(x1 + x2) / 2.0, float(y1 + y2) / 2.0)

    @staticmethod
    def _bbox(person):
        if "bbox" in person:
            return tuple(float(v) for v in person["bbox"])
        x, y = float(person["x"]), float(person["y"])
        return x, y, x + float(person["width"]), y + float(person["height"])

    @staticmethod
    def _shoulder_width(person):
        return float(person.get("shoulder_width_px", 0.0))

    @staticmethod
    def _iou(a, b):
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
        intersection = iw * ih
        area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
        area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
        union = area_a + area_b - intersection
        return intersection / union if union > 0 else 0.0

    def _matches_locked_target(self, candidate, frame_width, frame_height):
        if self.target is None:
            return False
        old_cx, old_cy = self._center(self.target)
        new_cx, new_cy = self._center(candidate)
        frame_diag = max(1.0, (frame_width ** 2 + frame_height ** 2) ** 0.5)
        center_distance = ((new_cx - old_cx) ** 2 + (new_cy - old_cy) ** 2) ** 0.5
        center_ok = center_distance / frame_diag <= self.center_tolerance

        old_box, new_box = self._bbox(self.target), self._bbox(candidate)
        iou_ok = self._iou(old_box, new_box) >= self.iou_threshold
        old_w = max(1.0, old_box[2] - old_box[0])
        old_h = max(1.0, old_box[3] - old_box[1])
        new_w = max(1.0, new_box[2] - new_box[0])
        new_h = max(1.0, new_box[3] - new_box[1])
        size_change = max(abs(new_w / old_w - 1.0), abs(new_h / old_h - 1.0))
        size_ok = size_change <= self.size_tolerance
        return (iou_ok or center_ok) and size_ok

    def _best_match(self, people, frame_width, frame_height):
        matches = [
            p for p in people
            if self._matches_locked_target(p, frame_width, frame_height)
        ]
        if not matches:
            return None
        old_cx, old_cy = self._center(self.target)
        return min(
            matches,
            key=lambda p: (
                ((self._center(p)[0] - old_cx) ** 2
                 + (self._center(p)[1] - old_cy) ** 2) ** 0.5
                / max(1.0, (frame_width ** 2 + frame_height ** 2) ** 0.5)
            )
        )

    def update(self, people, frame_width, frame_height, now=None):
        """Update lock state and return a result dictionary.

        `target` is the one person that downstream face tracking should follow.
        During SEARCHING/CONFIRMING it remains None until confirmation completes.
        """
        now = time.monotonic() if now is None else float(now)
        people = [
            p for p in (people or [])
            if self._shoulder_width(p) >= self.min_shoulder_width
        ]

        if not self.enabled:
            return self._result(None, people, now)

        if self.state == "LOCKED" and self.target is not None:
            match = self._best_match(people, frame_width, frame_height)
            if match is not None:
                self.target = dict(match)
                self.last_seen = now
                return self._result(self.target, people, now)

            self.state = "LOST"
            return self._result(None, people, now)

        if self.state == "LOST" and self.target is not None:
            if self.reacquire_target:
                match = self._best_match(people, frame_width, frame_height)
                if match is not None:
                    self.target = dict(match)
                    self.last_seen = now
                    self.state = "LOCKED"
                    print("[TARGET] Previous target reacquired")
                    return self._result(self.target, people, now)

            lost_for = now - (self.last_seen if self.last_seen is not None else now)
            if lost_for <= self.lost_timeout:
                return self._result(None, people, now)

            # Only after the configured grace period may DAZI select someone else.
            print("[TARGET] Previous target timeout; searching for a new target")
            self._clear_lock()

        if not people:
            self.state = "SEARCHING"
            self.pending = None
            self.pending_frames = 0
            return self._result(None, people, now)

        # Largest shoulder span is the relative-distance estimate for selection.
        candidate = max(people, key=self._shoulder_width)
        if self.pending is not None and self._matches_pending(candidate, frame_width, frame_height):
            self.pending = dict(candidate)
            self.pending_frames += 1
        else:
            self.pending = dict(candidate)
            self.pending_frames = 1

        self.state = "CONFIRMING"
        if self.pending_frames >= self.confirmation_frames:
            self.target = dict(self.pending)
            self.last_seen = now
            self.locked_at = now
            self.state = "LOCKED"
            self.pending = None
            self.pending_frames = 0
            print("[TARGET] Closest visitor LOCKED")
            return self._result(self.target, people, now)

        return self._result(None, people, now)

    def _matches_pending(self, candidate, frame_width, frame_height):
        if self.pending is None:
            return False
        old_cx, old_cy = self._center(self.pending)
        new_cx, new_cy = self._center(candidate)
        diagonal = max(1.0, (frame_width ** 2 + frame_height ** 2) ** 0.5)
        distance = ((new_cx - old_cx) ** 2 + (new_cy - old_cy) ** 2) ** 0.5
        return distance / diagonal <= self.center_tolerance

    def _clear_lock(self):
        self.target = None
        self.pending = None
        self.pending_frames = 0
        self.last_seen = None
        self.locked_at = None
        self.state = "SEARCHING"

    def reset(self):
        self._clear_lock()

    def _result(self, target, people, now):
        return {
            "state": self.state,
            "locked": self.state == "LOCKED",
            "target": dict(target) if target is not None else None,
            "candidate_count": len(people),
            "confirmation_frames": self.pending_frames,
            "required_confirmation_frames": self.confirmation_frames,
            "lost_seconds": (
                max(0.0, now - self.last_seen)
                if self.state == "LOST" and self.last_seen is not None else 0.0
            ),
        }
