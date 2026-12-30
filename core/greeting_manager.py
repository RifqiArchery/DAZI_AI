"""
DAZI dynamic greeting manager.
- Keeps the existing adaptive shoulder-width proximity state machine.
- Loads greetings.json from the DAZI project root and hot-reloads changes.
- Selects greetings without repetition per identity/personality until the bag is exhausted.
"""
import json
import random
import time
from collections import deque
from pathlib import Path
from statistics import median


class GreetingManager:
    def __init__(self, settings=None, greetings_path=None):
        settings = settings or {}
        self.enabled = bool(settings.get("enabled", True))
        self.near_multiplier = float(settings.get("near_multiplier", 1.25))
        self.reset_multiplier = float(settings.get("reset_multiplier", 1.10))
        self.min_near_ratio = float(settings.get("min_near_ratio", 0.16))
        self.leave_timeout = float(settings.get("leave_timeout", 3.0))
        self.baseline_alpha = float(settings.get("baseline_alpha", 0.04))
        self.history = deque(maxlen=int(settings.get("history_size", 15)))

        project_root = Path(__file__).resolve().parents[1]
        self.greetings_path = Path(greetings_path) if greetings_path else project_root / "greetings.json"
        if not self.greetings_path.is_absolute():
            self.greetings_path = project_root / self.greetings_path

        self._greetings_config = {}
        self._config_mtime = None
        self._last_config_check = 0.0
        self._bags = {}
        self._last_personality = None
        self._load_greetings(force=True)

        self.baseline = None
        self.greeted = False
        self.last_seen = None
        self.last_greeting = 0.0
        self.current_visitor_key = None

    def _load_greetings(self, force=False):
        now = time.monotonic()
        interval = float(self._greetings_config.get("reload_interval_seconds", 1.0))
        if not force and now - self._last_config_check < max(0.2, interval):
            return
        self._last_config_check = now
        try:
            mtime = self.greetings_path.stat().st_mtime
            if not force and self._config_mtime == mtime:
                return
            with self.greetings_path.open("r", encoding="utf-8") as file:
                loaded = json.load(file)
            if not isinstance(loaded, dict):
                raise ValueError("Root greetings.json harus berupa object JSON.")
            self._greetings_config = loaded
            self._config_mtime = mtime
            print(
                "[GREETING] Config loaded | personality="
                f"{loaded.get('active_personality', 'friendly')} | file={self.greetings_path}"
            )
        except FileNotFoundError:
            if force:
                print(f"[GREETING WARNING] File tidak ditemukan: {self.greetings_path}")
            self._greetings_config = {
                "enabled": True,
                "active_personality": "friendly",
                "language": "id-en",
                "selection_mode": "sequential",
                "avoid_repeat": True,
                "personalities": {
                    "friendly": {"enabled": True, "greetings": [
                        "Halo {name}! Good to see you again."
                    ]}
                }
            }
        except Exception as error:
            print("[GREETING CONFIG ERROR] Config lama tetap digunakan:", error)

    @staticmethod
    def _safe_name(identity):
        if isinstance(identity, dict):
            if not identity.get("known"):
                return "Pengunjung"
            return str(identity.get("name") or "Pengunjung")
        if isinstance(identity, str):
            return identity
        return "Pengunjung"

    def _choose_greeting(self, identity):
        self._load_greetings()
        cfg = self._greetings_config
        if not cfg.get("enabled", True):
            return None

        personality = str(cfg.get("active_personality", "friendly")).lower()
        personalities = cfg.get("personalities") or {}
        profile = personalities.get(personality) or personalities.get("friendly") or {}
        if not profile.get("enabled", True):
            profile = personalities.get("friendly") or {}
            personality = "friendly"

        name = self._safe_name(identity)
        known = name != "Pengunjung"
        people = cfg.get("people") or {}
        person_profile = people.get(name) if known else None
        if not person_profile:
            person_profile = people.get("unknown") or {}

        phrases = person_profile.get("greetings") or profile.get("greetings") or []
        if not phrases:
            phrases = ["Halo {name}, selamat datang. Ada yang bisa saya bantu?"]

        phrases = [str(p) for p in phrases if str(p).strip()]
        if not phrases:
            return None

        avoid_repeat = bool(cfg.get("avoid_repeat", True))
        mode = cfg.get("selection_mode", "sequential")
        per_person = bool(cfg.get("history_per_person", True))
        visitor_key = name if per_person else "all"
        bag_key = (visitor_key, personality)

        if not avoid_repeat:
            phrase = random.choice(phrases)
        else:
            bag = self._bags.get(bag_key, [])
            # Refill only after all current phrases have been used.
            valid_bag = [p for p in bag if p in phrases]
            if not valid_bag:
                valid_bag = list(phrases)
                if mode == "sequential":
                    random.shuffle(valid_bag)
            self._bags[bag_key] = valid_bag
            phrase = self._bags[bag_key].pop(0)

        try:
            return phrase.format(name=name)
        except (KeyError, ValueError):
            return phrase.replace("{name}", name)

    def update(self, people, now=None, identity=None):
        """
        Returns nearest, greeting, state and threshold.
        identity accepts InsightFace result: {name, known, similarity}.
        """
        self._load_greetings()
        if not self.enabled:
            return {"nearest": None, "greeting": None, "state": "DISABLED", "threshold": None}

        now = time.monotonic() if now is None else now
        if not people:
            if self.last_seen is not None and now - self.last_seen >= self.leave_timeout:
                self._reset_visitor()
            return {
                "nearest": None, "greeting": None,
                "state": "WAITING" if not self.greeted else "GREETED",
                "threshold": self._near_threshold()
            }

        self.last_seen = now
        nearest = max(people, key=lambda p: p.get("shoulder_width_px", 0))
        ratio = float(nearest.get("shoulder_ratio", 0.0))
        self.history.append(ratio)
        observed = median(self.history)
        if self.baseline is None:
            self.baseline = observed
        elif not self.greeted and observed < self.baseline * self.near_multiplier:
            self.baseline = (
                (1.0 - self.baseline_alpha) * self.baseline
                + self.baseline_alpha * observed
            )

        threshold = self._near_threshold()
        greeting = None
        if ratio >= threshold and not self.greeted:
            self.greeted = True
            self.last_greeting = now
            greeting = self._choose_greeting(identity)
            self.current_visitor_key = self._safe_name(identity)
            print(
                f"[GREETING] Visitor near | identity={self.current_visitor_key} "
                f"| shoulder={ratio:.3f} | threshold={threshold:.3f}"
            )

        state = "GREETED" if self.greeted else (
            "APPROACHING" if ratio >= threshold * self.reset_multiplier else "WAITING"
        )
        return {"nearest": nearest, "greeting": greeting, "state": state, "threshold": threshold}

    def _near_threshold(self):
        if self.baseline is None:
            return self.min_near_ratio
        return max(self.min_near_ratio, self.baseline * self.near_multiplier)

    def _reset_visitor(self):
        print("[GREETING] Visitor left. Greeting state reset.")
        self.greeted = False
        self.last_seen = None
        self.baseline = None
        self.current_visitor_key = None
        self.history.clear()
