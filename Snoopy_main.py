"""
Snoopy - A Desktop Study Companion (Modernized & Debugged)
----------------------------------------------------------
A single-file PyQt5 desktop pet application featuring vector graphics,
Pomodoro focus sessions, daily tasks, streak tracking, break reminders,
and custom accessories.

Run with:      python main.py
Package with:  pyinstaller --onefile --windowed --name Snoopy main.py
"""

import sys
import os
import json
import random
import math
from datetime import datetime, date, timedelta

from PyQt5.QtCore import Qt, QTimer, QPointF, QPoint, QRectF, QSize, QUrl, QUrlQuery
from PyQt5.QtGui import (
    QPainter, QPainterPath, QPen, QBrush, QColor, QFont, QIcon, QPixmap, QPolygonF,
    QLinearGradient, QRadialGradient, QMovie
)
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PyQt5.QtWidgets import (
    QApplication, QWidget, QMenu, QAction, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QListWidget, QListWidgetItem, QCheckBox,
    QSpinBox, QSystemTrayIcon, QStyle, QMessageBox, QFrame, QInputDialog,
    QDesktopWidget, QStackedWidget, QProgressBar, QScrollArea, QGridLayout, QSpacerItem, QSizePolicy, QTabWidget,
    QComboBox
)

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

APP_NAME = "Snoopy"


# ============================================================
# PERSISTENCE
# ============================================================

def get_data_dir():
    """Pick a writable per-user directory instead of assuming CWD is writable."""
    try:
        if sys.platform == "win32":
            base = os.environ.get("APPDATA") or os.path.expanduser("~")
        elif sys.platform == "darwin":
            base = os.path.expanduser("~/Library/Application Support")
        else:
            base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
        d = os.path.join(base, "SnoopyDesktopPet")
        os.makedirs(d, exist_ok=True)
        return d
    except Exception:
        d = os.path.join(os.path.expanduser("~"), ".snoopy_desktop_pet")
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
        return d


DATA_DIR = get_data_dir()
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
TODO_FILE = os.path.join(DATA_DIR, "todo.json")
STREAK_FILE = os.path.join(DATA_DIR, "streak.json")
STUDY_FILE = os.path.join(DATA_DIR, "study_history.json")

DEFAULT_SETTINGS = {
    "focus_minutes": 25,
    "break_minutes": 5,
    "speech_bubbles": True,
    "animations": True,
    "sounds": False,
    "always_on_top": True,
    "start_with_windows": False,
    "giphy_api_key": "",
    "accessories": {
        "cap": False,
        "mug": False,
        "sunglasses": False,
        "headphones": False,
    },
}


def load_json(path, default):
    try:
        if not os.path.exists(path):
            return json.loads(json.dumps(default))
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return json.loads(json.dumps(default))
        return data
    except Exception:
        return json.loads(json.dumps(default))


def save_json(path, data):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def load_settings():
    s = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
    merged = json.loads(json.dumps(DEFAULT_SETTINGS))
    merged.update({k: v for k, v in s.items() if k != "accessories"})
    if isinstance(s.get("accessories"), dict):
        merged["accessories"].update(s["accessories"])
    return merged


def load_todo():
    today = date.today().isoformat()
    data = load_json(TODO_FILE, {"date": today, "tasks": []})
    if data.get("date") != today:
        data = {"date": today, "tasks": []}
    if not isinstance(data.get("tasks"), list):
        data["tasks"] = []
    return data


def load_streak():
    default = {"total_blocks": 0, "today_blocks": 0, "date": date.today().isoformat(),
               "streak": 0, "last_study_date": None, "xp": 0, "level": 1, "achievements": []}
    data = load_json(STREAK_FILE, default)
    today = date.today().isoformat()
    if data.get("date") != today:
        data["today_blocks"] = 0
        data["date"] = today
    for k, v in default.items():
        data.setdefault(k, v)
    return data


def load_study_history():
    default = {"sessions": []}
    data = load_json(STUDY_FILE, default)
    if not isinstance(data.get("sessions"), list):
        data["sessions"] = []
    return data


def record_study_session(minutes, subject="General"):
    data = load_study_history()
    data["sessions"].append({
        "date": date.today().isoformat(),
        "minutes": int(minutes),
        "subject": subject or "General",
        "timestamp": datetime.now().isoformat(timespec="seconds")
    })
    data["sessions"] = data["sessions"][-500:]
    save_json(STUDY_FILE, data)


def study_totals():
    sessions = load_study_history().get("sessions", [])
    today = date.today().isoformat()
    today_minutes = sum(int(x.get("minutes", 0)) for x in sessions if x.get("date") == today)
    week_start = date.today() - timedelta(days=6)
    week_minutes = 0
    subjects = {}
    for x in sessions:
        try:
            d = date.fromisoformat(x.get("date", ""))
        except Exception:
            continue
        mins = int(x.get("minutes", 0))
        if d >= week_start:
            week_minutes += mins
            subject = x.get("subject") or "General"
            subjects[subject] = subjects.get(subject, 0) + mins
    top_subject = max(subjects, key=subjects.get) if subjects else "None yet"
    return today_minutes, week_minutes, top_subject, subjects


# ============================================================
# MESSAGES & SOUNDS
# ============================================================

MESSAGES = {
    "morning": [
        "GOOD MORNING! Ready to conquer the day?",
        "Coffee first, conquering the world second!",
        "Rise and shine, superstar!",
        "Morning! Let's make today count.",
    ],
    "afternoon": [
        "Still going strong? Love that for us.",
        "Keep that momentum going!",
        "Afternoon check-in: you're doing great.",
        "Halfway through the day, you got this.",
    ],
    "evening": [
        "Evening productivity mode: activated.",
        "Wrapping up the day like a champ.",
        "Golden hour, great focus hour.",
    ],
    "night": [
        "Hey... shouldn't we be sleeping soon?",
        "Your brain needs rest too, you know.",
        "Night owl mode. Just don't forget sleep!",
    ],
    "study_start": [
        "Focus mode: ON. Let's do this!",
        "Putting on my thinking hat!",
        "Alright, brains engaged. Go time!",
        "Study buddy reporting for duty!",
    ],
    "study_progress": [
        "You're doing great, keep going!",
        "Halfway there, don't stop now!",
        "Look at you being productive!",
        "Stay with it, almost there!",
    ],
    "level_up": ["LEVEL UP! Snoopy is proud of you! ⭐", "New level unlocked! Keep going! 🐶"],
    "study_complete": [
        "FOCUS COMPLETE! You did it!",
        "Boom! Another block in the books.",
        "Achievement unlocked: EXISTING productively!",
        "That's how it's done!",
    ],
    "break": [
        "STRETCH! Your body will thank you.",
        "Drink some water, hydrate or diedrate!",
        "Look away from the screen for a bit!",
        "Roll those shoulders, you've earned it.",
        "Five minutes of rest, no cheating!",
        "Your eyes deserve a break too.",
    ],
    "petting": [
        "HEY! That tickles!",
        "Again! Again!",
        "You're my favorite human!",
        "10/10 belly rub!",
        "Who's a good study buddy? ME!",
        "Ehehe, right there!",
    ],
    "task_complete": [
        "Task crushed! Nice work!",
        "One more thing off the list!",
        "Look at you getting things done!",
        "That's what I'm talking about!",
    ],
    "idle": [
        "You've got this!",
        "Hydrate or diedrate!",
        "Your brain deserves a snack.",
        "Don't forget to breathe!",
        "Just hanging out here if you need me.",
        "Click me if you want a belly rub!",
    ],
    "sleepy": [
        "Zzz... just resting my eyes...",
        "So... sleepy...",
        "Five more minutes...",
    ],
    "streak": [
        "Streak's looking good, keep it alive!",
        "Consistency is your superpower!",
        "Another day, another streak day!",
    ],
}


def say(category):
    options = MESSAGES.get(category) or MESSAGES["idle"]
    return random.choice(options)


def play_sound(kind="beep"):
    try:
        if HAS_WINSOUND:
            freqs = {"beep": 700, "complete": 900, "chime": 1200}
            winsound.Beep(freqs.get(kind, 700), 120)
        else:
            QApplication.beep()
    except Exception:
        pass


# ============================================================
# PARTICLES
# ============================================================

class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "kind", "color", "angle", "spin", "size")

    def __init__(self, x, y, kind="heart"):
        self.x = x
        self.y = y
        self.kind = kind
        self.angle = random.uniform(0, 360)
        self.spin = random.uniform(-8, 8)
        self.size = random.uniform(6, 12)
        if kind == "heart":
            self.vx = random.uniform(-0.6, 0.6)
            self.vy = random.uniform(-2.2, -1.4)
            self.max_life = random.uniform(40, 60)
            r, g, b = random.choice([(244, 63, 94), (251, 113, 133), (225, 29, 72)])
            self.color = QColor(r, g, b, 255)
        else:
            self.vx = random.uniform(-2.0, 2.0)
            self.vy = random.uniform(-3.0, -0.5)
            self.max_life = random.uniform(45, 70)
            self.color = QColor(*random.choice([
                (251, 191, 36), (56, 189, 248), (244, 63, 94),
                (74, 222, 128), (192, 132, 252)
            ]), 255)
        self.life = self.max_life

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.kind == "confetti":
            self.vy += 0.08
        self.angle += self.spin
        self.life -= 1
        return self.life > 0

    def draw(self, painter: QPainter):
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        c = QColor(self.color)
        c.setAlpha(alpha)
        painter.save()
        painter.translate(self.x, self.y)
        painter.rotate(self.angle)
        if self.kind == "heart":
            painter.setBrush(QBrush(c))
            painter.setPen(Qt.NoPen)
            s = self.size
            path = QPainterPath()
            path.moveTo(0, s * 0.3)
            path.cubicTo(-s, -s * 0.4, -s * 0.5, -s, 0, -s * 0.2)
            path.cubicTo(s * 0.5, -s, s, -s * 0.4, 0, s * 0.3)
            painter.drawPath(path)
        else:
            painter.setBrush(QBrush(c))
            painter.setPen(Qt.NoPen)
            painter.drawRect(QRectF(-self.size / 2, -self.size / 4, self.size, self.size / 2))
        painter.restore()


# ============================================================
# CHARACTER DRAWING
# ============================================================

def draw_snoopy(painter: QPainter, w, h, expression, accessories, phase,
                 tail_wag, breathing, blink):
    painter.save()
    cx, cy = w / 2, h * 0.62

    bob = math.sin(phase * 0.12) * (2 if expression in ("happy", "excited", "break") else 0.6)
    breathe = math.sin(breathing * 0.06) * 2

    body_w, body_h = w * 0.5, h * 0.34
    head_r = w * 0.30

    white = QColor(255, 255, 255)
    off_white = QColor(248, 250, 252)
    black = QColor(15, 23, 42)

    # Tail
    painter.save()
    tail_base = QPointF(cx - body_w * 0.42, cy + bob - breathe * 0.2)
    painter.translate(tail_base)
    painter.rotate(-25 + math.sin(tail_wag * 0.35) * 22)
    tail_path = QPainterPath()
    tail_path.moveTo(0, 0)
    tail_path.cubicTo(-10, -18, -6, -34, 4, -40)
    tail_path.cubicTo(10, -34, 10, -16, 6, 0)
    painter.setBrush(QBrush(off_white))
    painter.setPen(QPen(black, 1.8))
    painter.drawPath(tail_path)
    painter.restore()

    # Legs
    painter.setBrush(QBrush(off_white))
    painter.setPen(QPen(black, 1.8))
    leg_y = cy + body_h * 0.5 + bob
    for lx in (-1, -0.35, 0.35, 1):
        painter.drawEllipse(QRectF(cx + lx * body_w * 0.38 - 6, leg_y - 4, 12, 16))

    # Body
    body_rect = QRectF(cx - body_w / 2, cy - body_h / 2 + bob - breathe * 0.3,
                        body_w, body_h + breathe * 0.6)
    grad = QLinearGradient(body_rect.topLeft(), body_rect.bottomLeft())
    grad.setColorAt(0, white)
    grad.setColorAt(1, off_white)
    painter.setBrush(QBrush(grad))
    painter.setPen(QPen(black, 2))
    painter.drawEllipse(body_rect)

    # Collar
    collar_y = cy - body_h * 0.42 + bob
    painter.setBrush(QBrush(QColor(244, 63, 94)))
    painter.setPen(QPen(black, 1.5))
    painter.drawRoundedRect(QRectF(cx - body_w * 0.42, collar_y - 5, body_w * 0.84, 10), 5, 5)
    painter.setBrush(QBrush(QColor(251, 191, 36)))
    painter.drawEllipse(QRectF(cx - 5, collar_y - 5, 10, 10))

    # Accessory: Mug
    if accessories.get("mug"):
        mx, my = cx + body_w * 0.44, cy + body_h * 0.12 + bob
        painter.setBrush(QBrush(QColor(255, 255, 255)))
        painter.setPen(QPen(black, 1.5))
        painter.drawRoundedRect(QRectF(mx, my, 14, 16), 3, 3)
        painter.drawArc(QRectF(mx + 10, my + 3, 10, 10), -90 * 16, 180 * 16)
        painter.setBrush(QBrush(QColor(120, 53, 15)))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRectF(mx + 2, my + 2, 10, 4), 1, 1)

    # Head
    head_y = cy - body_h * 0.62 + bob * 1.2
    head_rect = QRectF(cx - head_r, head_y - head_r, head_r * 2, head_r * 2)

    # Ears
    painter.setBrush(QBrush(black))
    painter.setPen(QPen(black, 1.5))
    for side in (-1, 1):
        ear_path = QPainterPath()
        ex = cx + side * head_r * 0.85
        ear_path.moveTo(ex, head_y - head_r * 0.15)
        ear_flop = 6 if expression != "sleepy" else 2
        ear_path.cubicTo(ex + side * (18 + ear_flop), head_y + 6,
                          ex + side * (14 + ear_flop), head_y + head_r * 0.9,
                          ex + side * 4, head_y + head_r * 0.75)
        ear_path.cubicTo(ex - side * 2, head_y + head_r * 0.5,
                          ex - side * 2, head_y, ex, head_y - head_r * 0.15)
        painter.drawPath(ear_path)

    grad2 = QRadialGradient(head_rect.center(), head_r)
    grad2.setColorAt(0, white)
    grad2.setColorAt(1, off_white)
    painter.setBrush(QBrush(grad2))
    painter.setPen(QPen(black, 2.2))
    painter.drawEllipse(head_rect)

    # Muzzle
    muzzle_rect = QRectF(cx - head_r * 0.55, head_y + head_r * 0.05,
                          head_r * 1.1, head_r * 0.75)
    painter.setBrush(QBrush(white))
    painter.setPen(QPen(black, 1.5))
    painter.drawEllipse(muzzle_rect)

    # Eyes
    eye_y = head_y - head_r * 0.05
    if expression == "sleepy" or blink:
        painter.setPen(QPen(black, 2.5))
        for side in (-1, 1):
            ex = cx + side * head_r * 0.32
            painter.drawLine(QPointF(ex - 5, eye_y), QPointF(ex + 5, eye_y))
    elif expression in ("excited", "break"):
        painter.setBrush(QBrush(black))
        painter.setPen(Qt.NoPen)
        for side in (-1, 1):
            ex = cx + side * head_r * 0.32
            painter.drawEllipse(QPointF(ex, eye_y), 5, 6)
            painter.setBrush(QBrush(white))
            painter.drawEllipse(QPointF(ex - 1.5, eye_y - 1.5), 1.5, 1.5)
            painter.setBrush(QBrush(black))
    elif expression == "happy":
        painter.setPen(QPen(black, 2.5))
        for side in (-1, 1):
            ex = cx + side * head_r * 0.32
            path = QPainterPath()
            path.moveTo(ex - 5, eye_y + 2)
            path.quadTo(ex, eye_y - 5, ex + 5, eye_y + 2)
            painter.drawPath(path)
    else:
        painter.setBrush(QBrush(black))
        painter.setPen(Qt.NoPen)
        for side in (-1, 1):
            ex = cx + side * head_r * 0.32
            painter.drawEllipse(QPointF(ex, eye_y), 3.2, 4)

    # Sunglasses
    if accessories.get("sunglasses"):
        painter.setBrush(QBrush(QColor(15, 23, 42)))
        painter.setPen(QPen(black, 1.5))
        painter.drawRoundedRect(QRectF(cx - head_r * 0.55, eye_y - 5, head_r * 0.4, 11), 3, 3)
        painter.drawRoundedRect(QRectF(cx + head_r * 0.15, eye_y - 5, head_r * 0.4, 11), 3, 3)
        painter.drawLine(QPointF(cx - head_r * 0.15, eye_y), QPointF(cx + head_r * 0.15, eye_y))

    # Nose
    nose_y = head_y + head_r * 0.28
    painter.setBrush(QBrush(black))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(QPointF(cx, nose_y), 6, 4.5)

    # Mouth
    painter.setPen(QPen(black, 2))
    if expression in ("excited", "break"):
        path = QPainterPath()
        path.moveTo(cx - 9, nose_y + 4)
        path.quadTo(cx, nose_y + 15, cx + 9, nose_y + 4)
        painter.setBrush(QBrush(QColor(225, 29, 72)))
        painter.drawPath(path)
    elif expression == "happy":
        path = QPainterPath()
        path.moveTo(cx - 7, nose_y + 4)
        path.quadTo(cx, nose_y + 9, cx + 7, nose_y + 4)
        painter.drawPath(path)
    elif expression == "sleepy":
        painter.drawLine(QPointF(cx - 3, nose_y + 5), QPointF(cx + 3, nose_y + 5))
    else:
        path = QPainterPath()
        path.moveTo(cx - 4, nose_y + 4)
        path.quadTo(cx, nose_y + 6, cx + 4, nose_y + 4)
        painter.drawPath(path)

    # Headphones
    if accessories.get("headphones"):
        painter.setPen(QPen(QColor(71, 85, 105), 3.5))
        painter.setBrush(Qt.NoBrush)
        band = QRectF(cx - head_r * 0.75, head_y - head_r * 1.05, head_r * 1.5, head_r * 1.1)
        painter.drawArc(band, 10 * 16, 160 * 16)
        painter.setBrush(QBrush(QColor(99, 102, 241)))
        painter.setPen(QPen(black, 1.2))
        for side in (-1, 1):
            ex = cx + side * head_r * 0.78
            painter.drawEllipse(QPointF(ex, head_y - head_r * 0.05), 6, 9)

    # Graduation Cap
    if accessories.get("cap") or expression == "study":
        hat_y = head_y - head_r * 0.85
        painter.setBrush(QBrush(QColor(30, 41, 59)))
        painter.setPen(QPen(black, 1.5))
        board = QPolygonF([
            QPointF(cx - head_r * 0.7, hat_y),
            QPointF(cx, hat_y - head_r * 0.28),
            QPointF(cx + head_r * 0.7, hat_y),
            QPointF(cx, hat_y + head_r * 0.28),
        ])
        painter.drawPolygon(board)
        painter.drawEllipse(QRectF(cx - head_r * 0.22, hat_y - head_r * 0.12,
                                    head_r * 0.44, head_r * 0.3))
        painter.setPen(QPen(QColor(251, 191, 36), 2))
        painter.drawLine(QPointF(cx, hat_y - head_r * 0.05), QPointF(cx + head_r * 0.55, hat_y + head_r * 0.15))
        painter.setBrush(QBrush(QColor(251, 191, 36)))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx + head_r * 0.55, hat_y + head_r * 0.2), 3, 3)

    painter.restore()


def render_snoopy_pixmap(size=64, expression="happy"):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    draw_snoopy(painter, size, size * 1.3, expression, {}, 10, 10, 10, False)
    painter.end()
    return pix


# ============================================================
# GIF-BASED CHARACTER ANIMATION
# ============================================================
#
# Drop GIF files into GIF_DIR, one per state, named exactly as below.
# Any state you haven't supplied a GIF for automatically falls back to
# the built-in vector drawing (draw_snoopy), so the app keeps working
# while you add art one file at a time.
#
# Required states -> filename (case-sensitive), all inside GIF_DIR:
#
#   normal.gif      idle / default pose (used most of the time)
#   sleepy.gif      late-night / drowsy pose
#   excited.gif     petted / celebrating / leveling up
#   study.gif       during an active focus session
#   break.gif       during break time (often a "walking" loop)
#   happy.gif       used for the tray icon's still frame
#
# GIF requirements:
#   - Transparent background (GIF's 1-bit transparency is fine; PNG-sequence-
#     exported-to-GIF from a tool that preserves alpha looks best)
#   - Roughly square-ish or portrait aspect ratio close to WIDTH x HEIGHT
#     (220 x 260 in this app) since frames are stretched to fill that box
#   - Looping animation (most GIFs loop by default) rather than a one-shot
#   - Reasonable file size / frame count - this is redrawn at ~20fps

GIF_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "snoopy_gifs")

GIF_STATE_FILES = {
    "normal": "normal.gif",
    "sleepy": "sleepy.gif",
    "excited": "excited.gif",
    "study": "study.gif",
    "break": "break.gif",
    "happy": "happy.gif",
}


class CharacterAnimator:
    """
    Loads one QMovie per expression/state from GIF_DIR and hands back the
    current frame as a QPixmap. States with no GIF on disk simply aren't
    registered, so callers can fall back to the vector drawing for them.
    """

    def __init__(self, widget, gif_dir=GIF_DIR, state_files=None):
        self.widget = widget  # widget to repaint on new frames / to size pixmaps for
        self.gif_dir = gif_dir
        self.state_files = state_files or GIF_STATE_FILES
        self.movies = {}          # state -> QMovie
        self.current_state = None
        self._load_all()

    def _load_all(self):
        if not os.path.isdir(self.gif_dir):
            return
        for state, filename in self.state_files.items():
            path = os.path.join(self.gif_dir, filename)
            if not os.path.isfile(path):
                continue
            movie = QMovie(path)
            if not movie.isValid():
                continue
            movie.setCacheMode(QMovie.CacheAll)
            # Repaint whenever the GIF advances a frame, so playback speed
            # follows the GIF's own timing rather than the 50ms poll tick.
            movie.frameChanged.connect(lambda _frame, w=self.widget: w.update())
            self.movies[state] = movie

    def has_state(self, state):
        return state in self.movies

    def available_states(self):
        return sorted(self.movies.keys())

    def set_state(self, state):
        """Switch the active/playing movie. No-op if state has no GIF or is already active."""
        if state == self.current_state:
            return
        if self.current_state in self.movies:
            self.movies[self.current_state].stop()
        if state in self.movies:
            self.movies[state].start()
            self.current_state = state
        else:
            self.current_state = None

    def current_pixmap(self):
        """Returns the current frame's QPixmap for the active state, or None."""
        if self.current_state is None or self.current_state not in self.movies:
            return None
        return self.movies[self.current_state].currentPixmap()

    def reload(self):
        """Re-scan gif_dir, e.g. after the user drops in new files at runtime."""
        for movie in self.movies.values():
            movie.stop()
        self.movies.clear()
        self.current_state = None
        self._load_all()


# ============================================================
# TODO WINDOW
# ============================================================

class TodoWindow(QDialog):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setWindowTitle("Today's Tasks")
        self.setMinimumSize(340, 420)
        self.data = load_todo()

        self.setStyleSheet("""
            QDialog { background-color: #0f172a; color: #f8fafc; font-family: 'Segoe UI', sans-serif; }
            QLabel { font-weight: 700; font-size: 15px; color: #f8fafc; }
            QListWidget { background: #1e293b; border: 1px solid #334155; border-radius: 12px; color: #f8fafc; padding: 6px; }
            QListWidget::item { padding: 8px; border-radius: 6px; }
            QListWidget::item:hover { background: #334155; }
            QLineEdit { background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 8px; color: #f8fafc; }
            QPushButton { background: #6366f1; border: none; border-radius: 8px; color: white; padding: 8px 14px; font-weight: 600; }
            QPushButton:hover { background: #4f46e5; }
            QPushButton#removeBtn { background: #ef4444; }
            QPushButton#removeBtn:hover { background: #dc2626; }
        """)

        layout = QVBoxLayout(self)
        title = QLabel("📋 TODAY'S TASKS")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)

        entry_row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Add a new task...")
        self.entry.returnPressed.connect(self.add_task)
        entry_row.addWidget(self.entry)

        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self.add_task)
        entry_row.addWidget(add_btn)
        layout.addLayout(entry_row)

        remove_btn = QPushButton("Remove Selected")
        remove_btn.setObjectName("removeBtn")
        remove_btn.clicked.connect(self.remove_selected)
        layout.addWidget(remove_btn)

        self.refresh()

    def refresh(self):
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for i, task in enumerate(self.data["tasks"]):
            item = QListWidgetItem(task.get("text", ""))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if task.get("done") else Qt.Unchecked)
            item.setData(Qt.UserRole, i)
            self.list_widget.addItem(item)
        self.list_widget.blockSignals(False)
        try:
            self.list_widget.itemChanged.disconnect(self.on_item_changed)
        except TypeError:
            pass
        self.list_widget.itemChanged.connect(self.on_item_changed)

    def add_task(self):
        text = self.entry.text().strip()
        if not text:
            return
        self.data["tasks"].append({"text": text, "done": False})
        self.entry.clear()
        save_json(TODO_FILE, self.data)
        self.refresh()

    def remove_selected(self):
        row = self.list_widget.currentRow()
        if row < 0:
            return
        del self.data["tasks"][row]
        save_json(TODO_FILE, self.data)
        self.refresh()

    def on_item_changed(self, item):
        idx = item.data(Qt.UserRole)
        try:
            was_done = self.data["tasks"][idx].get("done", False)
            now_done = item.checkState() == Qt.Checked
            self.data["tasks"][idx]["done"] = now_done
            save_json(TODO_FILE, self.data)
            if now_done and not was_done:
                self.pet.on_task_completed()
        except (IndexError, KeyError):
            pass


# ============================================================
# SETTINGS DIALOG
# ============================================================

class SettingsDialog(QDialog):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setWindowTitle("Snoopy Settings")
        self.setMinimumWidth(320)
        self.setStyleSheet("""
            QDialog { background-color: #0f172a; color: #f8fafc; font-family: 'Segoe UI', sans-serif; }
            QLabel { font-size: 13px; color: #cbd5e1; }
            QSpinBox { background: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 4px; color: #f8fafc; }
            QCheckBox { color: #f8fafc; spacing: 8px; }
            QPushButton { background: #6366f1; border: none; border-radius: 8px; color: white; padding: 8px 16px; font-weight: 600; }
            QPushButton:hover { background: #4f46e5; }
            QPushButton#cancelBtn { background: #334155; }
            QPushButton#cancelBtn:hover { background: #475569; }
        """)

        layout = QVBoxLayout(self)

        def row(label_text, widget):
            r = QHBoxLayout()
            r.addWidget(QLabel(label_text))
            r.addWidget(widget)
            layout.addLayout(r)

        self.focus_spin = QSpinBox()
        self.focus_spin.setRange(1, 180)
        self.focus_spin.setValue(pet.settings["focus_minutes"])
        row("Focus duration (min):", self.focus_spin)

        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        self.break_spin.setValue(pet.settings["break_minutes"])
        row("Break duration (min):", self.break_spin)

        self.bubbles_check = QCheckBox("Enable speech bubbles")
        self.bubbles_check.setChecked(pet.settings["speech_bubbles"])
        layout.addWidget(self.bubbles_check)

        self.anim_check = QCheckBox("Enable animations")
        self.anim_check.setChecked(pet.settings["animations"])
        layout.addWidget(self.anim_check)

        self.sound_check = QCheckBox("Enable sounds")
        self.sound_check.setChecked(pet.settings["sounds"])
        layout.addWidget(self.sound_check)

        self.top_check = QCheckBox("Always on top")
        self.top_check.setChecked(pet.settings["always_on_top"])
        layout.addWidget(self.top_check)

        self.startup_check = QCheckBox("Start with Windows")
        self.startup_check.setChecked(pet.settings["start_with_windows"])
        layout.addWidget(self.startup_check)

        note = QLabel("Preferences auto-save locally.")
        note.setStyleSheet("color: #64748b; font-size: 11px;")
        layout.addWidget(note)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def save(self):
        s = self.pet.settings
        s["focus_minutes"] = self.focus_spin.value()
        s["break_minutes"] = self.break_spin.value()
        s["speech_bubbles"] = self.bubbles_check.isChecked()
        s["animations"] = self.anim_check.isChecked()
        s["sounds"] = self.sound_check.isChecked()
        s["always_on_top"] = self.top_check.isChecked()
        s["start_with_windows"] = self.startup_check.isChecked()
        save_json(SETTINGS_FILE, s)
        self.pet.apply_settings()
        self.accept()


# ============================================================
# GIPHY SEARCH & IMPORT
# ============================================================
#
# Lets the user search Giphy from inside the app and assign a result
# directly to one of the character's states (saves it into GIF_DIR under
# the right filename and hot-reloads CharacterAnimator so it applies
# immediately, no restart needed).
#
# Requires a free Giphy API key from https://developers.giphy.com/ - the
# user enters their own key; nothing is bundled or hardcoded here.

GIPHY_SEARCH_URL = "https://api.giphy.com/v1/gifs/search"
GIPHY_RATING = "g"  # restrict results to general-audience content

STATE_LABELS = {
    "normal": "Normal (idle)",
    "sleepy": "Sleepy (late night)",
    "excited": "Excited (petted)",
    "study": "Study",
    "break": "Break",
    "happy": "Happy (tray icon)",
}


class GiphySearchDialog(QDialog):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setWindowTitle("Giphy Search")
        self.resize(640, 560)
        self.setModal(False)
        self.nam = QNetworkAccessManager(self)
        self._active_replies = []  # keep references alive until finished

        self.setStyleSheet("""
            QDialog { background: #0f172a; color: #f8fafc; font-family: 'Segoe UI', sans-serif; }
            QLineEdit, QComboBox { background: #1e293b; border: 1px solid #334155; border-radius: 8px;
                padding: 8px; color: #f8fafc; }
            QPushButton { background: #6366f1; border: none; border-radius: 8px; color: white;
                padding: 8px 14px; font-weight: 600; }
            QPushButton:hover { background: #4f46e5; }
            QLabel#muted { color: #94a3b8; font-size: 11px; }
            QLabel#status { color: #94a3b8; font-size: 12px; }
            QFrame#resultCard { background: #1e293b; border: 1px solid #334155; border-radius: 10px; }
        """)

        root = QVBoxLayout(self)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Giphy API key:"))
        self.api_key_edit = QLineEdit(self.pet.settings.get("giphy_api_key", ""))
        self.api_key_edit.setPlaceholderText("Paste your free key from developers.giphy.com")
        key_row.addWidget(self.api_key_edit, 1)
        save_key_btn = QPushButton("Save key")
        save_key_btn.clicked.connect(self._save_key)
        key_row.addWidget(save_key_btn)
        root.addLayout(key_row)

        hint = QLabel(
            'Don\'t have a key? Get a free one at '
            '<a href="https://developers.giphy.com/">developers.giphy.com</a> '
            '(Create an app - API key). Results are restricted to G-rated content.'
        )
        hint.setObjectName("muted")
        hint.setOpenExternalLinks(True)
        root.addWidget(hint)

        search_row = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Search Giphy, e.g. 'happy dog dancing'")
        self.query_edit.returnPressed.connect(self.do_search)
        search_row.addWidget(self.query_edit, 1)
        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.do_search)
        search_row.addWidget(search_btn)
        root.addLayout(search_row)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status")
        root.addWidget(self.status_label)

        root.addWidget(self._build_assigned_row_container())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.results_container = QWidget()
        self.results_grid = QGridLayout(self.results_container)
        self.results_grid.setSpacing(10)
        scroll.setWidget(self.results_container)
        root.addWidget(scroll, 1)

    def _build_assigned_row_container(self):
        box = QFrame()
        box.setObjectName("resultCard")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(10, 10, 10, 10)
        header = QLabel("Currently assigned")
        header.setStyleSheet("font-weight: 600; font-size: 12px; color: #cbd5e1;")
        lay.addWidget(header)
        self.assigned_row = QHBoxLayout()
        lay.addLayout(self.assigned_row)
        self._refresh_assigned_row()
        return box

    def _refresh_assigned_row(self):
        while self.assigned_row.count():
            item = self.assigned_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        any_assigned = False
        for state, filename in GIF_STATE_FILES.items():
            path = os.path.join(GIF_DIR, filename)
            if not os.path.isfile(path):
                continue
            any_assigned = True
            cell = QVBoxLayout()
            label = QLabel(STATE_LABELS.get(state, state))
            label.setStyleSheet("font-size: 10px; color: #94a3b8;")
            label.setAlignment(Qt.AlignCenter)
            remove_btn = QPushButton("✕ Remove")
            remove_btn.setObjectName("danger")
            remove_btn.clicked.connect(lambda checked=False, s=state: self._remove_assigned(s))
            wrapper = QWidget()
            wl = QVBoxLayout(wrapper)
            wl.setContentsMargins(4, 4, 4, 4)
            wl.addWidget(label)
            wl.addWidget(remove_btn)
            self.assigned_row.addWidget(wrapper)

        if not any_assigned:
            none_label = QLabel("None yet - search below and click Use to assign one.")
            none_label.setObjectName("muted")
            self.assigned_row.addWidget(none_label)
        self.assigned_row.addStretch()

    def _remove_assigned(self, state):
        path = os.path.join(GIF_DIR, GIF_STATE_FILES[state])
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception as e:
            self.status_label.setText(f"Couldn't remove file: {e}")
            return
        self.pet.animator.reload()
        self.pet.animator.set_state(self.pet.expression)
        self.status_label.setText(f"Removed {STATE_LABELS.get(state, state)} - back to the drawn character.")
        self._refresh_assigned_row()

    def _save_key(self):
        self.pet.settings["giphy_api_key"] = self.api_key_edit.text().strip()
        save_json(SETTINGS_FILE, self.pet.settings)
        self.status_label.setText("API key saved.")

    def _clear_results(self):
        while self.results_grid.count():
            item = self.results_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def do_search(self):
        api_key = self.pet.settings.get("giphy_api_key", "").strip()
        if not api_key:
            QMessageBox.information(
                self, "API key needed",
                "Enter and save your Giphy API key first (get one free at developers.giphy.com)."
            )
            return
        query = self.query_edit.text().strip()
        if not query:
            return

        self._clear_results()
        self.status_label.setText("Searching...")

        url = QUrl(GIPHY_SEARCH_URL)
        q = QUrlQuery()
        q.addQueryItem("api_key", api_key)
        q.addQueryItem("q", query)
        q.addQueryItem("limit", "12")
        q.addQueryItem("rating", GIPHY_RATING)
        url.setQuery(q)

        reply = self.nam.get(QNetworkRequest(url))
        self._active_replies.append(reply)
        reply.finished.connect(lambda r=reply: self._on_search_reply(r))

    def _on_search_reply(self, reply):
        if reply in self._active_replies:
            self._active_replies.remove(reply)
        if reply.error() != QNetworkReply.NoError:
            self.status_label.setText(f"Search failed: {reply.errorString()}")
            reply.deleteLater()
            return
        try:
            payload = json.loads(bytes(reply.readAll()).decode("utf-8"))
        except Exception as e:
            self.status_label.setText(f"Couldn't parse response: {e}")
            reply.deleteLater()
            return
        reply.deleteLater()

        meta = payload.get("meta", {})
        if meta.get("status") and meta.get("status") != 200:
            self.status_label.setText(f"Giphy error: {meta.get('msg', 'request failed')} (check your API key)")
            return

        results = payload.get("data", [])
        if not results:
            self.status_label.setText("No results.")
            return
        self.status_label.setText(f"{len(results)} results - pick a state and click Use.")

        for i, item in enumerate(results):
            row, col = divmod(i, 3)
            self.results_grid.addWidget(self._build_result_card(item), row, col)

    def _build_result_card(self, item):
        card = QFrame()
        card.setObjectName("resultCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 8, 8, 8)

        thumb = QLabel("Loading...")
        thumb.setFixedSize(180, 120)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setStyleSheet("color: #64748b;")
        lay.addWidget(thumb)

        title = item.get("title") or "(untitled)"
        title_label = QLabel(title[:40] + ("..." if len(title) > 40 else ""))
        title_label.setWordWrap(True)
        title_label.setStyleSheet("font-size: 11px; color: #cbd5e1;")
        lay.addWidget(title_label)

        images = item.get("images", {})
        thumb_url = (images.get("fixed_width_small") or images.get("fixed_width") or {}).get("url")
        original_url = (images.get("original") or {}).get("url")

        if thumb_url:
            treply = self.nam.get(QNetworkRequest(QUrl(thumb_url)))
            self._active_replies.append(treply)
            treply.finished.connect(lambda r=treply, lbl=thumb: self._on_thumb_loaded(r, lbl))

        controls = QHBoxLayout()
        state_combo = QComboBox()
        for key, label in STATE_LABELS.items():
            state_combo.addItem(label, key)
        controls.addWidget(state_combo, 1)

        use_btn = QPushButton("Use")
        use_btn.setEnabled(bool(original_url))
        use_btn.clicked.connect(lambda checked=False, url=original_url, combo=state_combo, t=title:
                                 self._use_gif(url, combo.currentData(), t))
        controls.addWidget(use_btn)
        lay.addLayout(controls)

        return card

    def _on_thumb_loaded(self, reply, label):
        if reply in self._active_replies:
            self._active_replies.remove(reply)
        if reply.error() != QNetworkReply.NoError:
            label.setText("(preview failed)")
            reply.deleteLater()
            return
        data = bytes(reply.readAll())
        reply.deleteLater()
        pix = QPixmap()
        if pix.loadFromData(data) and not pix.isNull():
            label.setPixmap(pix.scaled(180, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            label.setText("")
        else:
            label.setText("(no preview)")

    def _use_gif(self, original_url, state, title):
        if not original_url or not state:
            return
        self.status_label.setText(f"Downloading '{title}' for {STATE_LABELS.get(state, state)}...")
        reply = self.nam.get(QNetworkRequest(QUrl(original_url)))
        self._active_replies.append(reply)
        reply.finished.connect(lambda r=reply, s=state: self._on_gif_downloaded(r, s))

    def _on_gif_downloaded(self, reply, state):
        if reply in self._active_replies:
            self._active_replies.remove(reply)
        if reply.error() != QNetworkReply.NoError:
            self.status_label.setText(f"Download failed: {reply.errorString()}")
            reply.deleteLater()
            return
        data = bytes(reply.readAll())
        reply.deleteLater()

        try:
            os.makedirs(GIF_DIR, exist_ok=True)
            path = os.path.join(GIF_DIR, GIF_STATE_FILES[state])
            with open(path, "wb") as f:
                f.write(data)
        except Exception as e:
            self.status_label.setText(f"Couldn't save file: {e}")
            return

        # Hot-reload: rebuild the animator's movies from disk and re-apply
        # the current expression so the new GIF shows immediately.
        self.pet.animator.reload()
        self.pet.animator.set_state(self.pet.expression)
        self.status_label.setText(f"Saved as {GIF_STATE_FILES[state]} and applied!")
        self._refresh_assigned_row()


# ============================================================
# BREAK OVERLAY
# ============================================================

class BreakOverlay(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)

        try:
            geo = QDesktopWidget().screenGeometry()
        except Exception:
            geo = QApplication.primaryScreen().geometry()
        self.setGeometry(geo)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        self.title_label = QLabel("🐶 BREAK TIME!")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setStyleSheet("color: #f8fafc; font-size: 36px; font-weight: 900; font-family: 'Segoe UI';")
        layout.addWidget(self.title_label)

        self.msg_label = QLabel("You've earned a break.\nStand up. Stretch. Drink some water.")
        self.msg_label.setAlignment(Qt.AlignCenter)
        self.msg_label.setStyleSheet("color: #94a3b8; font-size: 18px; margin-top: 8px;")
        layout.addWidget(self.msg_label)

        self.countdown_label = QLabel("05:00")
        self.countdown_label.setAlignment(Qt.AlignCenter)
        self.countdown_label.setStyleSheet("color: #fbbf24; font-size: 64px; font-weight: 900; margin: 20px;")
        layout.addWidget(self.countdown_label)

        end_btn = QPushButton("Resume Work / End Break")
        end_btn.setFixedWidth(260)
        end_btn.setStyleSheet(
            "QPushButton { padding: 14px; font-size: 15px; font-weight: 700; border-radius: 12px; "
            "background-color: #f43f5e; color: white; border: none; } "
            "QPushButton:hover { background-color: #e11d48; }"
        )
        end_btn.clicked.connect(self.pet.end_break)
        btn_wrap = QHBoxLayout()
        btn_wrap.setAlignment(Qt.AlignCenter)
        btn_wrap.addWidget(end_btn)
        layout.addLayout(btn_wrap)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(15, 23, 42, 210))

    def set_countdown(self, seconds):
        m, s = divmod(max(0, seconds), 60)
        self.countdown_label.setText(f"{m:02d}:{s:02d}")

    def set_message(self, text):
        self.msg_label.setText(text)


# ============================================================
# MAIN PET WIDGET
# ============================================================

class SnoopyPet(QWidget):
    WIDTH = 220
    HEIGHT = 260

    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        self.streak_data = load_streak()

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(self.WIDTH, self.HEIGHT)
        self._place_default()

        # State
        self.state = "IDLE"
        self.expression = "normal"
        self.phase = 0
        self.tail_phase = 0
        self.breathing_phase = 0
        self.blink = False
        self.particles = []
        self.speech_text = ""
        self.speech_ticks_left = 0

        self._drag_pos = None
        self._press_pos = None
        self._dragging = False

        # Pomodoro
        self.timer_mode = "STOPPED"
        self.remaining_seconds = 0
        self.pomo_timer = QTimer(self)
        self.pomo_timer.timeout.connect(self._tick_pomodoro)

        self.break_overlay = None
        self.break_walk_dir = 1
        self.break_walk_x = None

        self.todo_window = None
        self.settings_dialog = None
        self.dashboard = None
        self.giphy_dialog = None

        # GIF-based character animation (falls back to vector drawing per-state
        # for any expression that has no GIF file yet in assets/snoopy_gifs/)
        self.animator = CharacterAnimator(self)
        self.animator.set_state(self.expression)

        # Animation timer
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._on_tick)
        self.anim_timer.start(50)

        # Message timer
        self.message_timer = QTimer(self)
        self.message_timer.timeout.connect(self._maybe_idle_message)
        self.message_timer.start(20000)

        self.setContextMenuPolicy(Qt.DefaultContextMenu)
        self.tray = None

        self._greet_on_startup()

    def _place_default(self):
        try:
            screen = QApplication.primaryScreen().availableGeometry()
        except Exception:
            screen = None
        if screen:
            self.move(screen.width() - self.WIDTH - 60, screen.height() - self.HEIGHT - 60)
        else:
            self.move(200, 200)

    def _greet_on_startup(self):
        hour = datetime.now().hour
        if 5 <= hour < 12:
            cat = "morning"
        elif 12 <= hour < 17:
            cat = "afternoon"
        elif 17 <= hour < 22:
            cat = "evening"
        else:
            cat = "night"
        self.set_expression_from_time(hour)
        self.say(cat)

    def set_expression_from_time(self, hour):
        if hour >= 22 or hour < 6:
            self.expression = "sleepy"
        else:
            self.expression = "normal"

    def apply_settings(self):
        flags = Qt.FramelessWindowHint | Qt.Tool
        if self.settings.get("always_on_top", True):
            flags |= Qt.WindowStaysOnTopHint
        if flags == self.windowFlags():
            # Nothing actually changed - skip setWindowFlags entirely.
            # Calling it unconditionally forces Qt to destroy and recreate
            # the native window handle every time Settings is saved, which
            # can crash the whole app (especially on Windows) if it happens
            # while other windows (Dashboard/Settings) are mid-close.
            return
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def say(self, category):
        if not self.settings.get("speech_bubbles", True):
            return
        self.speech_text = say(category)
        self.speech_ticks_left = 70

    def _maybe_idle_message(self):
        if self.state == "IDLE" and random.random() < 0.5:
            self.say("idle")

    def spawn_hearts(self, n=8):
        for _ in range(n):
            x = self.WIDTH / 2 + random.uniform(-30, 30)
            y = self.HEIGHT * 0.5 + random.uniform(-10, 10)
            self.particles.append(Particle(x, y, "heart"))

    def spawn_confetti(self, n=24):
        for _ in range(n):
            x = self.WIDTH / 2 + random.uniform(-40, 40)
            y = self.HEIGHT * 0.35
            self.particles.append(Particle(x, y, "confetti"))

    def _on_tick(self):
        self.phase += 1
        self.breathing_phase += 1
        if self.settings.get("animations", True):
            self.tail_phase += 1 if self.state in ("PETTED", "CELEBRATING", "BREAK") else 0.3

        if self.phase % random.randint(60, 140) == 0:
            self.blink = True
        elif self.blink and self.phase % 4 == 0:
            self.blink = False

        self.particles = [p for p in self.particles if p.update()]

        if self.speech_ticks_left > 0:
            self.speech_ticks_left -= 1
            if self.speech_ticks_left == 0:
                self.speech_text = ""

        if self.state == "BREAK":
            self._roam_step()

        self._sync_expression()
        self.update()

    def _sync_expression(self):
        if self.state in ("PETTED", "CELEBRATING"):
            self.expression = "excited"
        elif self.state == "STUDY":
            self.expression = "study"
        elif self.state == "BREAK":
            self.expression = "break"
        elif self.state == "SLEEPY":
            self.expression = "sleepy"
        else:
            hour = datetime.now().hour
            self.expression = "sleepy" if (hour >= 23 or hour < 6) else "normal"
        self.animator.set_state(self.expression)

    def _roam_step(self):
        if self.break_walk_x is None:
            self.break_walk_x = self.x()
        try:
            screen = QApplication.primaryScreen().availableGeometry()
        except Exception:
            return
        speed = 2.5
        self.break_walk_x += speed * self.break_walk_dir
        if self.break_walk_x < screen.x():
            self.break_walk_x = screen.x()
            self.break_walk_dir = 1
        elif self.break_walk_x > screen.x() + screen.width() - self.WIDTH:
            self.break_walk_x = screen.x() + screen.width() - self.WIDTH
            self.break_walk_dir = -1
        bottom_y = screen.y() + screen.height() - self.HEIGHT - 10
        self.move(int(self.break_walk_x), bottom_y)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Ambient Glow during focus mode
        if self.timer_mode in ("FOCUS", "PAUSED_FOCUS"):
            glow = QRadialGradient(self.WIDTH / 2, self.HEIGHT * 0.55, 80)
            glow.setColorAt(0, QColor(99, 102, 241, 60))
            glow.setColorAt(1, QColor(99, 102, 241, 0))
            painter.setBrush(QBrush(glow))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(self.WIDTH / 2, self.HEIGHT * 0.55), 80, 80)

        gif_frame = self.animator.current_pixmap()
        if gif_frame is not None and not gif_frame.isNull():
            painter.drawPixmap(self.rect(), gif_frame)
        else:
            draw_snoopy(
                painter, self.WIDTH, self.HEIGHT, self.expression,
                self.settings.get("accessories", {}), self.phase,
                self.tail_phase, self.breathing_phase, self.blink
            )

        for p in self.particles:
            p.draw(painter)

        if self.timer_mode in ("FOCUS", "PAUSED_FOCUS"):
            self._draw_pill(painter, f"FOCUS  {self._fmt(self.remaining_seconds)}", QColor(99, 102, 241))
        elif self.timer_mode == "BREAK":
            self._draw_pill(painter, f"BREAK  {self._fmt(self.remaining_seconds)}", QColor(245, 158, 11))

        if self.speech_text and self.settings.get("speech_bubbles", True):
            self._draw_speech_bubble(painter, self.speech_text)

    def _fmt(self, seconds):
        m, s = divmod(max(0, int(seconds)), 60)
        return f"{m:02d}:{s:02d}"

    def _draw_pill(self, painter, text, color):
        painter.save()
        font = QFont("Segoe UI", 9, QFont.Bold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        tw = metrics.horizontalAdvance(text) + 24
        rect = QRectF(self.WIDTH / 2 - tw / 2, self.HEIGHT - 26, tw, 22)
        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rect, 11, 11)
        painter.setPen(QPen(Qt.white))
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.restore()

    def _draw_speech_bubble(self, painter, text):
        painter.save()
        font = QFont("Segoe UI", 9)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        max_w = 170
        words = text.split()
        lines, cur = [], ""
        for word in words:
            trial = (cur + " " + word).strip()
            if metrics.horizontalAdvance(trial) > max_w and cur:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)

        line_h = metrics.height()
        bubble_w = min(max_w + 24, max(metrics.horizontalAdvance(l) for l in lines) + 24)
        bubble_h = line_h * len(lines) + 16
        bubble_x = max(4, min(self.WIDTH - bubble_w - 4, self.WIDTH / 2 - bubble_w / 2))
        bubble_y = 2

        path = QPainterPath()
        rect = QRectF(bubble_x, bubble_y, bubble_w, bubble_h)
        path.addRoundedRect(rect, 10, 10)
        tail = QPainterPath()
        tip_x = self.WIDTH / 2
        tail.moveTo(tip_x - 8, bubble_y + bubble_h - 1)
        tail.lineTo(tip_x + 4, bubble_y + bubble_h - 1)
        tail.lineTo(tip_x - 2, bubble_y + bubble_h + 10)
        tail.closeSubpath()
        path.addPath(tail)

        painter.setBrush(QBrush(QColor(15, 23, 42, 240)))
        painter.setPen(QPen(QColor(51, 65, 85), 1.2))
        painter.drawPath(path)

        painter.setPen(QPen(QColor(248, 250, 252)))
        ty = bubble_y + 14
        for line in lines:
            painter.drawText(QRectF(bubble_x, ty - 12, bubble_w, line_h), Qt.AlignCenter, line)
            ty += line_h
        painter.restore()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPos()
            self._drag_pos = QPoint(
                int(event.globalPos().x() - self.frameGeometry().x()),
                int(event.globalPos().y() - self.frameGeometry().y())
            )
            self._dragging = False
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self._drag_pos is not None:
            diff = event.globalPos() - self._press_pos
            distance = math.hypot(diff.x(), diff.y())
            if distance > 4:
                self._dragging = True
            new_x = int(event.globalPos().x() - self._drag_pos.x())
            new_y = int(event.globalPos().y() - self._drag_pos.y())
            self.move(new_x, new_y)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self._dragging:
                self.on_petted()
            self._drag_pos = None
            self._press_pos = None
            self._dragging = False
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.open_dashboard()
            event.accept()

    def on_petted(self, strong=False):
        self.state = "PETTED"
        self.spawn_hearts(14 if strong else 8)
        self.say("petting")
        if self.settings.get("sounds"):
            play_sound("beep")
        QTimer.singleShot(1800 if strong else 1200, self._end_petted)

    def _end_petted(self):
        if self.state == "PETTED":
            self.state = "IDLE"

    def on_task_completed(self):
        self._award_xp(20)
        self.spawn_confetti()
        self.state = "CELEBRATING"
        self.say("task_complete")
        if self.settings.get("sounds"):
            play_sound("complete")
        QTimer.singleShot(1800, self._end_celebrating)

    def _end_celebrating(self):
        if self.state == "CELEBRATING":
            self.state = "IDLE"

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 8px; padding: 4px; }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #6366f1; color: white; }
            QMenu::separator { height: 1px; background: #334155; margin: 4px 0px; }
        """)

        dashboard_action = menu.addAction("✨ Open Study Hub")
        dashboard_action.triggered.connect(self.open_dashboard)

        study_menu = menu.addMenu("Study Timer")
        study_menu.addAction("Start Focus").triggered.connect(self.start_focus)
        study_menu.addAction("Pause").triggered.connect(self.pause_focus)
        study_menu.addAction("Resume").triggered.connect(self.resume_focus)
        study_menu.addAction("Reset").triggered.connect(self.reset_focus)
        study_menu.addAction("Stop").triggered.connect(self.stop_focus)
        study_menu.addSeparator()

        duration_menu = study_menu.addMenu("Set Focus Duration")
        for mins in (5, 10, 15, 20, 25, 30, 45, 60):
            act = duration_menu.addAction(f"{mins} minutes")
            act.triggered.connect(lambda checked, m=mins: self.set_focus_minutes(m))
        duration_menu.addAction("Custom...").triggered.connect(self.set_custom_focus_minutes)

        menu.addAction("Break Mode Now").triggered.connect(self.start_break)
        menu.addAction("Daily To-Do").triggered.connect(self.open_todo)
        menu.addAction("🎬 Giphy Search").triggered.connect(self.open_giphy_search)

        wardrobe_menu = menu.addMenu("Wardrobe")
        acc = self.settings["accessories"]
        for key, label in (("cap", "Graduation Cap"), ("mug", "Coffee Mug"),
                            ("sunglasses", "Sunglasses"), ("headphones", "Headphones")):
            act = wardrobe_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(acc.get(key, False))
            act.triggered.connect(lambda checked, k=key: self.toggle_accessory(k, checked))

        ambiance_menu = menu.addMenu("Ambiance")
        amb_action = ambiance_menu.addAction("Enable Ambiance Sound")
        amb_action.setCheckable(True)
        amb_action.setChecked(self.settings.get("sounds", False))
        amb_action.triggered.connect(self.toggle_ambiance)

        menu.addAction("Settings").triggered.connect(self.open_settings)

        streak_action = menu.addAction(
            f"🔥 Streak: {self.streak_data['streak']}d | Today: {self.streak_data['today_blocks']} | "
            f"Total: {self.streak_data['total_blocks']}"
        )
        streak_action.setEnabled(False)

        menu.addAction("About").triggered.connect(self.show_about)
        menu.addSeparator()
        menu.addAction("Exit").triggered.connect(self.quit_app)

        menu.exec_(event.globalPos())

    def toggle_accessory(self, key, checked):
        self.settings["accessories"][key] = checked
        save_json(SETTINGS_FILE, self.settings)

    def toggle_ambiance(self, checked):
        self.settings["sounds"] = checked
        save_json(SETTINGS_FILE, self.settings)
        if checked:
            play_sound("chime")

    def show_about(self):
        QMessageBox.information(
            self, "About Snoopy",
            "Snoopy Desktop Companion\n\n"
            "An original, procedurally-drawn desktop pet for study sessions, "
            "to-do tracking, and break reminders.\n\n"
            "Data is stored locally at:\n" + DATA_DIR
        )

    def quit_app(self):
        save_json(SETTINGS_FILE, self.settings)
        save_json(STREAK_FILE, self.streak_data)
        QApplication.quit()

    def set_focus_minutes(self, minutes):
        self.settings["focus_minutes"] = minutes
        save_json(SETTINGS_FILE, self.settings)

    def set_custom_focus_minutes(self):
        minutes, ok = QInputDialog.getInt(
            self, "Custom Focus Duration", "Minutes:", self.settings["focus_minutes"], 1, 240
        )
        if ok:
            self.set_focus_minutes(minutes)

    def start_focus(self):
        if hasattr(self, "dashboard") and self.dashboard is not None:
            self.current_subject = self.dashboard.subject.text().strip() or "General"
        elif not hasattr(self, "current_subject"):
            self.current_subject = "General"
        if self.timer_mode == "FOCUS":
            return
        if self.timer_mode == "PAUSED_FOCUS":
            # Resume instead of wiping progress back to the full duration.
            self.resume_focus()
            return
        self.timer_mode = "FOCUS"
        self.remaining_seconds = self.settings["focus_minutes"] * 60
        self.state = "STUDY"
        self.say("study_start")
        self.pomo_timer.stop()
        self.pomo_timer.start(1000)

    def pause_focus(self):
        if self.timer_mode == "FOCUS":
            self.timer_mode = "PAUSED_FOCUS"
            self.pomo_timer.stop()

    def resume_focus(self):
        if self.timer_mode == "PAUSED_FOCUS":
            self.timer_mode = "FOCUS"
            self.pomo_timer.start(1000)

    def reset_focus(self):
        self.pomo_timer.stop()
        self.timer_mode = "STOPPED"
        self.remaining_seconds = 0
        self.state = "IDLE"

    def stop_focus(self):
        self.pomo_timer.stop()
        self.timer_mode = "STOPPED"
        self.remaining_seconds = 0
        self.state = "IDLE"

    def _tick_pomodoro(self):
        if self.timer_mode == "FOCUS":
            self.remaining_seconds -= 1
            if self.remaining_seconds == self.settings["focus_minutes"] * 30:
                self.say("study_progress")
            if self.remaining_seconds <= 0:
                self._on_focus_complete()
        elif self.timer_mode == "BREAK":
            self.remaining_seconds -= 1
            if self.break_overlay:
                self.break_overlay.set_countdown(self.remaining_seconds)
            if self.remaining_seconds % 15 == 0:
                msg = say("break")
                self.speech_text = msg
                self.speech_ticks_left = 70
                if self.break_overlay:
                    self.break_overlay.set_message(msg)
            if self.remaining_seconds <= 0:
                self.end_break()

    def _on_focus_complete(self):
        self.pomo_timer.stop()
        self._record_completed_block()
        self.state = "CELEBRATING"
        self.timer_mode = "STOPPED"  # avoid a stale "FOCUS 00:00" pill during the celebration
        self.spawn_confetti()
        self.say("study_complete")
        if self.settings.get("sounds"):
            play_sound("complete")
        QTimer.singleShot(1500, self._maybe_start_break)

    def _maybe_start_break(self):
        # Guard against a race: if the user hit Reset/Stop during the 1.5s
        # celebration window, don't force a break to start out from under them.
        if self.state == "CELEBRATING":
            self.start_break()

    def _record_completed_block(self):
        today = date.today().isoformat()
        sd = self.streak_data
        if sd["date"] != today:
            sd["today_blocks"] = 0
            sd["date"] = today

        last = sd.get("last_study_date")
        if last != today:
            if last == (date.today() - timedelta(days=1)).isoformat():
                sd["streak"] += 1
            else:
                sd["streak"] = 1
            sd["last_study_date"] = today

        sd["today_blocks"] += 1
        sd["total_blocks"] += 1
        self._award_xp(50)
        record_study_session(self.settings.get("focus_minutes", 25), getattr(self, "current_subject", "General"))
        save_json(STREAK_FILE, sd)
        if sd["streak"] > 1:
            self.say("streak")

    def _award_xp(self, amount):
        sd = self.streak_data
        old_level = int(sd.get("level", 1))
        sd["xp"] = int(sd.get("xp", 0)) + int(amount)
        sd["level"] = 1 + sd["xp"] // 250
        if sd["level"] > old_level:
            self.say("level_up")
            self.spawn_confetti()
        save_json(STREAK_FILE, sd)

    def start_break(self):
        self.pomo_timer.stop()
        self.timer_mode = "BREAK"
        self.state = "BREAK"
        self.remaining_seconds = self.settings["break_minutes"] * 60
        self.break_walk_x = None

        if self.break_overlay is None:
            self.break_overlay = BreakOverlay(self)
        self.break_overlay.set_countdown(self.remaining_seconds)
        self.break_overlay.set_message(say("break"))
        self.break_overlay.show()
        self.raise_()

        self.pomo_timer.start(1000)

    def end_break(self):
        self.pomo_timer.stop()
        self.timer_mode = "STOPPED"
        self.state = "IDLE"
        if self.break_overlay:
            self.break_overlay.hide()
        self._place_default()
        self.say("idle")

    def open_dashboard(self):
        if self.dashboard is None:
            self.dashboard = DashboardWindow(self, self)
        self.dashboard.refresh()
        self.dashboard.show()
        self.dashboard.raise_()
        self.dashboard.activateWindow()

    def open_giphy_search(self):
        if self.giphy_dialog is None:
            self.giphy_dialog = GiphySearchDialog(self, self)
        self.giphy_dialog.show()
        self.giphy_dialog.raise_()
        self.giphy_dialog.activateWindow()

    def open_todo(self):
        if self.todo_window is None or not self.todo_window.isVisible():
            self.todo_window = TodoWindow(self)
        self.todo_window.show()
        self.todo_window.raise_()
        self.todo_window.activateWindow()

    def open_settings(self):
        dlg = SettingsDialog(self, self)
        dlg.exec_()

    def closeEvent(self, event):
        self.quit_app()
        event.accept()


# ============================================================
# MODERN DASHBOARD
# ============================================================

class StudyRoomWidget(QWidget):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(80)
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def _tick(self):
        self.phase = (self.phase + 1) % 360
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()

        grad = QLinearGradient(0, 0, 0, r.height())
        grad.setColorAt(0, QColor("#1e293b"))
        grad.setColorAt(1, QColor("#0f172a"))
        p.fillRect(r, QBrush(grad))

        # Window
        wx, wy, ww, wh = 26, 22, 150, 105
        p.setBrush(QColor("#334155"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(wx, wy, ww, wh, 12, 12)
        p.setPen(QPen(QColor("#475569"), 4))
        p.drawLine(int(wx + ww / 2), wy + 8, int(wx + ww / 2), wy + wh - 8)
        p.drawLine(wx + 8, int(wy + wh / 2), wx + ww - 8, int(wy + wh / 2))

        # Moon / Sun
        is_night = datetime.now().hour >= 19 or datetime.now().hour < 6
        p.setBrush(QColor("#fbbf24" if not is_night else "#fef08a"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(wx + 100, wy + 20, 24, 24)

        # Floor
        p.setBrush(QColor("#1e1b4b"))
        p.drawRect(0, r.height() - 48, r.width(), 48)

        # Desk
        dx, dy = int(max(190, r.width() * 0.34)), r.height() - 110
        p.setBrush(QColor("#312e81"))
        p.drawRoundedRect(dx, dy, min(330, r.width() - dx - 35), 18, 6, 6)
        p.setPen(QPen(QColor("#1e1b4b"), 6))
        p.drawLine(dx + 25, dy + 18, dx + 25, r.height() - 42)
        p.drawLine(dx + min(305, r.width() - dx - 55), dy + 18, dx + min(305, r.width() - dx - 55), r.height() - 42)

        # Laptop
        lx, ly = dx + 65, dy - 42
        p.setBrush(QColor("#475569"))
        p.drawRoundedRect(lx, ly, 120, 70, 8, 8)
        p.setBrush(QColor("#38bdf8"))
        p.drawRoundedRect(lx + 7, ly + 7, 106, 55, 4, 4)
        p.setBrush(QColor("#64748b"))
        p.drawRoundedRect(lx - 12, ly + 67, 144, 9, 4, 4)

        # Books
        for i, c in enumerate((QColor("#f43f5e"), QColor("#3b82f6"), QColor("#10b981"))):
            p.setBrush(c)
            p.drawRect(dx + 205 + i * 22, dy - 25 - i * 3, 18, 25 + i * 3)

        # Snoopy Indicator
        bob = math.sin(math.radians(self.phase * 2)) * 2
        cx, cy = dx + 170, int(round(dy - 18 + bob))
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#0f172a"), 2))
        p.drawEllipse(cx, cy, 38, 30)
        p.setBrush(QColor("#0f172a"))
        p.drawEllipse(cx + 22, cy + 2, 16, 12)
        p.drawEllipse(cx + 9, cy + 12, 4, 4)
        p.drawEllipse(cx + 25, cy + 12, 4, 4)

        if self.pet.timer_mode in ("FOCUS", "PAUSED_FOCUS"):
            p.setPen(QPen(QColor(99, 102, 241, 120), 3))
            p.drawEllipse(cx - 7, cy - 7, 52, 44)
        p.end()


class DashboardWindow(QDialog):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setWindowTitle("Snoopy • Study Hub")
        self.resize(980, 680)
        self.setMinimumSize(820, 600)
        self.setModal(False)

        self.setStyleSheet("""
            QDialog { background: #0f172a; color: #f8fafc; font-family: 'Segoe UI', sans-serif; }
            QLabel#brand { font-size: 28px; font-weight: 900; color: #f8fafc; }
            QLabel#hero { font-size: 13px; color: #94a3b8; }
            QLabel#section { font-size: 18px; font-weight: 800; color: #f8fafc; }
            QFrame#card { background: #1e293b; border: 1px solid #334155; border-radius: 16px; }
            QLabel#statValue { font-size: 22px; font-weight: 800; color: #f8fafc; }
            QLabel#statLabel { color: #94a3b8; font-size: 12px; }
            QLabel#muted { color: #94a3b8; font-size: 12px; }
            QLineEdit { background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 10px; color: #f8fafc; }
            QPushButton { border: 0; border-radius: 10px; padding: 10px 16px; font-weight: 700; }
            QPushButton#primary { background: #6366f1; color: white; }
            QPushButton#primary:hover { background: #4f46e5; }
            QPushButton#soft { background: #334155; color: #f8fafc; }
            QPushButton#soft:hover { background: #475569; }
            QPushButton#danger { background: #451a03; color: #f97316; }
            QListWidget { background: #0f172a; border: 1px solid #334155; border-radius: 12px; padding: 8px; color: #f8fafc; }
            QListWidget::item { padding: 10px; border-radius: 8px; }
            QListWidget::item:hover { background: #1e293b; }
            QProgressBar { background: #334155; border: 0; border-radius: 6px; height: 10px; text-align: center; }
            QProgressBar::chunk { background: #6366f1; border-radius: 6px; }
            QTabWidget::pane { border: none; }
            QTabBar::tab { background: #1e293b; color: #94a3b8; padding: 10px 20px; border-top-left-radius: 8px; border-top-right-radius: 8px; font-weight: 600; }
            QTabBar::tab:selected { background: #6366f1; color: white; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(15)

        header = QHBoxLayout()
        box = QVBoxLayout()
        brand = QLabel("🐶 Snoopy")
        brand.setObjectName("brand")
        self.greeting = QLabel("Good evening. Let's make today count.")
        self.greeting.setObjectName("hero")
        box.addWidget(brand)
        box.addWidget(self.greeting)
        header.addLayout(box)
        header.addStretch()

        settings = QPushButton("⚙ Settings")
        settings.setObjectName("soft")
        settings.clicked.connect(self.pet.open_settings)
        header.addWidget(settings)

        giphy_btn = QPushButton("🎬 Giphy")
        giphy_btn.setObjectName("soft")
        giphy_btn.clicked.connect(self.pet.open_giphy_search)
        header.addWidget(giphy_btn)

        close = QPushButton("Close")
        close.setObjectName("soft")
        close.clicked.connect(self.hide)
        header.addWidget(close)
        root.addLayout(header)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        for attr, icon, label in [("streak_card", "🔥", "Streak"), ("today_card", "⏱", "Today"), ("week_card", "📚", "This week"), ("xp_card", "⭐", "Level")]:
            card, val = self._stat_card(icon, label, "0")
            setattr(self, attr, card)
            setattr(self, attr.replace('_card', '_value'), val)
            stats.addWidget(card)
        root.addLayout(stats)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        # Tab 1: Focus
        focus_tab = QWidget()
        fl = QHBoxLayout(focus_tab)
        fl.setSpacing(15)

        left = QFrame()
        left.setObjectName("card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(20, 20, 20, 20)
        ll.addWidget(QLabel("Focus session", objectName="section"))

        self.subject = QLineEdit()
        self.subject.setPlaceholderText("What are you studying? e.g. Mathematics")
        ll.addWidget(self.subject)

        self.timer_label = QLabel("25:00")
        self.timer_label.setAlignment(Qt.AlignCenter)
        self.timer_label.setStyleSheet("font-size: 56px; font-weight: 900; margin: 16px; color: #f8fafc;")
        ll.addWidget(self.timer_label)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        ll.addWidget(self.progress)

        self.mode_label = QLabel("Ready when you are.")
        self.mode_label.setAlignment(Qt.AlignCenter)
        self.mode_label.setObjectName("muted")
        ll.addWidget(self.mode_label)

        controls = QHBoxLayout()
        self.dash_buttons = {}
        for text, slot, name in [("▶ Start", self.pet.start_focus, "primary"), ("Ⅱ Pause", self.pet.pause_focus, "soft"), ("↺ Reset", self.pet.reset_focus, "danger")]:
            b = QPushButton(text)
            b.setObjectName(name)
            b.clicked.connect(slot)
            controls.addWidget(b)
            self.dash_buttons[text] = b
        ll.addLayout(controls)
        ll.addStretch()
        fl.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(20, 20, 20, 20)
        rl.addWidget(QLabel("Today's tasks", objectName="section"))

        self.tasks = QListWidget()
        rl.addWidget(self.tasks, 1)

        row = QHBoxLayout()
        add = QPushButton("＋ Add task")
        add.setObjectName("soft")
        add.clicked.connect(self._add_task)
        manage = QPushButton("Manage")
        manage.setObjectName("soft")
        manage.clicked.connect(self.pet.open_todo)
        row.addWidget(add)
        row.addWidget(manage)
        rl.addLayout(row)
        fl.addWidget(right, 1)

        self.tabs.addTab(focus_tab, "🎯 Focus")

        # Tab 2: Study Room
        room_tab = QWidget()
        rl2 = QVBoxLayout(room_tab)
        rl2.setContentsMargins(0, 10, 0, 0)
        self.room = StudyRoomWidget(pet)
        rl2.addWidget(self.room)
        room_note = QLabel("Your study room updates automatically as you earn XP and increase your level.")
        room_note.setObjectName("muted")
        rl2.addWidget(room_note)
        self.tabs.addTab(room_tab, "🏠 Room")

        # Tab 3: Progress
        progress_tab = QWidget()
        pl = QVBoxLayout(progress_tab)
        pl.setSpacing(12)
        self.progress_title = QLabel("Your progress")
        self.progress_title.setObjectName("section")
        pl.addWidget(self.progress_title)

        self.progress_info = QLabel()
        self.progress_info.setObjectName("hero")
        pl.addWidget(self.progress_info)

        self.achievements = QListWidget()
        pl.addWidget(self.achievements, 1)
        self.tabs.addTab(progress_tab, "🏆 Progress")

        root.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        self.status = QLabel("● Snoopy is online")
        self.status.setStyleSheet("color: #34d399; font-weight: 700;")
        footer.addWidget(self.status)
        footer.addStretch()
        footer.addWidget(QLabel("All session data is stored locally."))
        root.addLayout(footer)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(500)
        self.refresh()

    def _stat_card(self, icon, label, value):
        card = QFrame()
        card.setObjectName("card")
        lay = QHBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        i = QLabel(icon)
        i.setStyleSheet("font-size: 22px;")
        box = QVBoxLayout()
        val = QLabel(value)
        val.setObjectName("statValue")
        lab = QLabel(label)
        lab.setObjectName("statLabel")
        box.addWidget(val)
        box.addWidget(lab)
        lay.addWidget(i)
        lay.addLayout(box)
        return card, val

    def _add_task(self):
        text, ok = QInputDialog.getText(self, "New task", "What are you working on?")
        if ok and text.strip():
            data = load_todo()
            data["tasks"].append({"text": text.strip(), "done": False})
            save_json(TODO_FILE, data)
            self.refresh()

    def refresh(self):
        now = datetime.now()
        h = now.hour
        self.greeting.setText(("Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening") + ". Let's make today count.")
        sd = self.pet.streak_data
        today, week, top, subjects = study_totals()

        self.streak_value.setText(f"{sd.get('streak', 0)} days")
        self.today_value.setText(f"{today // 60}h {today % 60:02d}m")
        self.week_value.setText(f"{week // 60}h {week % 60:02d}m")
        self.xp_value.setText(f"Lv {sd.get('level', 1)}")

        mode = self.pet.timer_mode
        remaining = self.pet.remaining_seconds if mode in ("FOCUS", "PAUSED_FOCUS", "BREAK") else self.pet.settings.get("focus_minutes", 25) * 60
        self.timer_label.setText(self.pet._fmt(remaining))
        self.mode_label.setText({
            "FOCUS": "Deep focus in progress • stay with it.",
            "PAUSED_FOCUS": "Paused • your work is waiting.",
            "BREAK": "Break time • recharge.",
            "STOPPED": "Ready when you are."
        }.get(mode, "Ready"))

        total = max(1, self.pet.settings.get("focus_minutes", 25) * 60)
        self.progress.setValue(max(0, min(100, int(100 * (total - remaining) / total))) if mode in ("FOCUS", "PAUSED_FOCUS") else 0)

        # Keep the Focus controls in sync with actual state: "Start" becomes
        # "Resume" while paused, and Pause/Reset disable themselves when
        # they'd be a no-op, instead of silently doing nothing on click.
        start_btn = self.dash_buttons.get("▶ Start")
        pause_btn = self.dash_buttons.get("Ⅱ Pause")
        reset_btn = self.dash_buttons.get("↺ Reset")
        if start_btn is not None:
            start_btn.setText("▶ Resume" if mode == "PAUSED_FOCUS" else "▶ Start")
            start_btn.setEnabled(mode != "FOCUS")
        if pause_btn is not None:
            pause_btn.setEnabled(mode == "FOCUS")
        if reset_btn is not None:
            reset_btn.setEnabled(mode in ("FOCUS", "PAUSED_FOCUS", "BREAK"))

        data = load_todo()
        self.tasks.clear()
        for task in data.get("tasks", []):
            item = QListWidgetItem(("✓  " if task.get("done") else "○  ") + task.get("text", ""))
            self.tasks.addItem(item)

        xp = int(sd.get("xp", 0))
        level = int(sd.get("level", 1))
        into = xp % 250
        self.progress_info.setText(f"Level {level}  •  {into}/250 XP to next level  •  Top subject this week: {top}")

        self.achievements.clear()
        checks = [
            ("🐾 First Steps", sd.get("total_blocks", 0) >= 1, "Complete your first focus session"),
            ("🔥 One Week", sd.get("streak", 0) >= 7, "Reach a 7-day streak"),
            ("📚 10 Hours", week >= 600, "Study for 10 hours in a rolling week"),
            ("⭐ Level 5", level >= 5, "Reach Snoopy level 5"),
            ("✓ Task Master", sum(1 for x in data.get("tasks", []) if x.get("done")) >= 5, "Complete 5 tasks today")
        ]
        for name, unlocked, desc in checks:
            item = QListWidgetItem(("🏆 " if unlocked else "🔒 ") + name + "  —  " + desc)
            self.achievements.addItem(item)

    def closeEvent(self, event):
        event.ignore()
        self.hide()


# ============================================================
# SYSTEM TRAY
# ============================================================

def setup_tray(app, pet):
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    tray = QSystemTrayIcon()
    happy_gif_path = os.path.join(GIF_DIR, GIF_STATE_FILES["happy"])
    if os.path.isfile(happy_gif_path):
        temp_movie = QMovie(happy_gif_path)
        temp_movie.jumpToFrame(0)
        icon_pixmap = temp_movie.currentPixmap().scaled(
            64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
    else:
        icon_pixmap = render_snoopy_pixmap(64, "happy")
    tray.setIcon(QIcon(icon_pixmap))
    tray.setToolTip(APP_NAME)

    menu = QMenu()
    menu.addAction("Show Snoopy").triggered.connect(lambda: (pet.show(), pet.raise_()))
    menu.addAction("Study Timer").triggered.connect(pet.start_focus)
    menu.addAction("To-Do").triggered.connect(pet.open_todo)

    pause_action = menu.addAction("Pause Pet")
    pause_action.setCheckable(True)

    def toggle_pause(checked):
        if checked:
            pet.anim_timer.stop()
        else:
            pet.anim_timer.start(50)

    pause_action.triggered.connect(toggle_pause)
    menu.addAction("Settings").triggered.connect(pet.open_settings)
    menu.addSeparator()
    menu.addAction("Exit").triggered.connect(pet.quit_app)

    tray.setContextMenu(menu)

    def on_activated(reason):
        if reason == QSystemTrayIcon.Trigger:
            if pet.isVisible():
                pet.hide()
            else:
                pet.show()
                pet.raise_()

    tray.activated.connect(on_activated)
    tray.show()
    pet.tray = tray
    return tray


# ============================================================
# ENTRY POINT
# ============================================================

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # Without this, an unhandled exception raised inside any button/menu
    # click handler propagates up through Qt's C++ event loop and can abort
    # the whole process with no visible error - especially in a --windowed
    # PyInstaller build where there's no console to show a traceback. This
    # logs it to a file next to the app's data instead of crashing silently.
    def log_uncaught(exc_type, exc_value, exc_tb):
        import traceback
        try:
            log_path = os.path.join(DATA_DIR, "crash_log.txt")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"\n--- {datetime.now().isoformat()} ---\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
        except Exception:
            pass
        traceback.print_exception(exc_type, exc_value, exc_tb)
    sys.excepthook = log_uncaught

    pet = SnoopyPet()
    pet.show()

    tray = setup_tray(app, pet)
    if tray is None:
        app.setQuitOnLastWindowClosed(True)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
