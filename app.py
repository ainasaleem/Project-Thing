"""
Project Thing | Robotic Hand Control & Telemetry Dashboard

Layout (mirrors the four-panel reference design):
    1. Hand Control      - gesture presets + per-finger sliders
    2. 3D Visualization  - live, animated robotic hand
    3. Telemetry         - rolling joint-angle chart (freeze / clear / window)
    4. Hand Status       - per-finger position, flexion and joint angles
    +  Gesture Library   - save, execute and review gestures + event log
"""

import time
from datetime import datetime

import plotly.graph_objects as go
import streamlit as st

from robotic_hand import RoboticHand
from file_manager import FileManager
from gestures import Gesture
from hand_visualizer import HandVisualizer

st.set_page_config(
    page_title="Project Thing | Robotic Simulator",
    page_icon="🖐️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FINGERS = ["Thumb", "Index", "Middle", "Ring", "Pinky"]

GESTURES = {
    "Open Palm": [0, 0, 0, 0, 0],
    "Fist": [90, 90, 90, 90, 90],
    "Pointing": [90, 0, 90, 90, 90],
    "Pinch": [90, 90, 0, 0, 0],
}
GESTURE_ICONS = {"Open Palm": "✋", "Fist": "✊", "Pointing": "☝️", "Pinch": "🤏"}

FINGER_COLORS = {
    "Thumb": "#FF6B6B",
    "Index": "#4DABF7",
    "Middle": "#FFD43B",
    "Ring": "#B197FC",
    "Pinky": "#38D9A9",
}

def _stretch_kwargs():
    """Newer Streamlit uses width='stretch'; older uses use_container_width=True."""
    try:
        major, minor = (int(x) for x in st.__version__.split(".")[:2])
        if (major, minor) >= (1, 50):
            return {"width": "stretch"}
    except ValueError:
        pass
    return {"use_container_width": True}


STRETCH = _stretch_kwargs()

ANIM_FRAMES = 8
ANIM_DELAY = 0.025
MAX_HISTORY = 400

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp {
    font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
}
.stApp { background: radial-gradient(1200px 600px at 15% -10%, #12203a 0%, #0a0f18 55%); }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px; }

/* Cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #0f141c;
    border: 1px solid #1e2a3d !important;
    border-radius: 16px;
    box-shadow: 0 8px 28px rgba(0, 0, 0, .35);
}

/* Header */
.hx-header { display:flex; align-items:center; justify-content:space-between;
             flex-wrap:wrap; gap:14px; margin-bottom:6px; }
.hx-brand  { display:flex; align-items:center; gap:14px; }
.hx-logo   { width:46px; height:46px; border-radius:12px; display:grid; place-items:center;
             background:linear-gradient(135deg,#19d3c5,#2f7bff); font-size:24px;
             box-shadow:0 0 22px rgba(25,211,197,.35); }
.hx-title  { font-size:1.9rem; font-weight:800; letter-spacing:.06em; color:#f1f6ff; line-height:1.1; }
.hx-sub    { font-size:.85rem; color:#8fa3bf; letter-spacing:.04em; margin-top:2px; }
.hx-chips  { display:flex; gap:10px; flex-wrap:wrap; }
.hx-chip   { display:inline-flex; align-items:center; gap:8px; padding:7px 14px; border-radius:999px;
             font-size:.76rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase;
             background:#111b2b; border:1px solid #223149; color:#c9d6ea; }
.hx-dot    { width:8px; height:8px; border-radius:50%; background:#19d3c5; box-shadow:0 0 10px #19d3c5; }
.hx-chip.ok   .hx-dot { background:#2ee59d; box-shadow:0 0 10px #2ee59d; }
.hx-chip.bad  { border-color:#7a2630; color:#ffb4bd; }
.hx-chip.bad  .hx-dot { background:#ff5470; box-shadow:0 0 10px #ff5470; }
.hx-chip.info .hx-dot { background:#4dabf7; box-shadow:0 0 10px #4dabf7; }

/* Panel headings */
.hx-panel  { display:flex; align-items:center; gap:10px; margin:2px 0 8px 0; }
.hx-num    { width:24px; height:24px; border-radius:7px; display:grid; place-items:center;
             background:rgba(25,211,197,.14); color:#19d3c5; font-weight:700; font-size:.8rem; }
.hx-ptitle { font-size:1.02rem; font-weight:700; color:#eaf1fc; letter-spacing:.02em; }
.hx-psub   { font-size:.78rem; color:#7f93b0; margin:-4px 0 10px 34px; }
.hx-label  { font-size:.72rem; font-weight:600; color:#7f93b0; letter-spacing:.12em;
             text-transform:uppercase; margin:10px 0 4px 0; }

/* Buttons */
.stButton > button {
    border-radius: 12px; font-weight: 600; letter-spacing: .02em;
    border: 1px solid #25344d; background: #131d2e; color: #dce7f7;
    transition: all .15s ease;
}
.stButton > button:hover { border-color:#19d3c5; color:#19d3c5; transform: translateY(-1px); }
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg,#19d3c5,#1fa8d6); color:#04121a; border:none;
    box-shadow: 0 4px 18px rgba(25,211,197,.30);
}
.stButton > button[kind="primary"]:hover { color:#04121a; filter:brightness(1.08); }

/* Finger status cards */
.hx-fcard  { background:#111a29; border:1px solid #1f2d44; border-radius:14px; padding:14px 14px 12px 14px; }
.hx-fname  { font-size:.74rem; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }
.hx-fval   { font-size:1.9rem; font-weight:800; color:#f1f6ff; line-height:1.15; margin-top:2px; }
.hx-fval small { font-size:.9rem; color:#7f93b0; font-weight:600; margin-left:2px; }
.hx-bar    { height:6px; border-radius:6px; background:#1a2740; margin:8px 0 8px 0; overflow:hidden; }
.hx-bar > span { display:block; height:100%; border-radius:6px; }
.hx-state  { font-size:.76rem; color:#9fb2cd; }

/* Status table */
table.hx-table { width:100%; border-collapse:separate; border-spacing:0; font-size:.88rem;
                 border:1px solid #1f2d44; border-radius:12px; overflow:hidden; }
table.hx-table th { background:#131d2e; color:#8fa3bf; font-weight:600; font-size:.74rem;
                    letter-spacing:.1em; text-transform:uppercase; padding:10px 8px; text-align:center; }
table.hx-table td { padding:10px 8px; text-align:center; color:#e6eefb; border-top:1px solid #1a2740;
                    font-variant-numeric: tabular-nums; }
table.hx-table td.rowname { text-align:left; color:#8fa3bf; font-weight:600; background:#101827;
                            font-size:.78rem; letter-spacing:.04em; }
table.hx-table tr:hover td { background:#122035; }
.hx-note { font-size:.74rem; color:#6f839f; margin-top:8px; }

/* Event log */
.hx-log   { font-family: 'JetBrains Mono', ui-monospace, Consolas, monospace; font-size:.8rem;
            color:#b8c8e0; line-height:1.7; }
.hx-log .t   { color:#5f7491; }
.hx-log .ok  { color:#2ee59d; } .hx-log .err { color:#ff6b81; } .hx-log .inf { color:#4dabf7; }

/* Sliders / tabs */
div[data-testid="stSlider"] label p { font-weight:600; color:#cfdbef; }
button[data-baseweb="tab"] { font-weight:600; }
.hx-footer { text-align:center; color:#5b6f8c; font-size:.76rem; margin-top:18px; letter-spacing:.05em; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
for _f in FINGERS:
    st.session_state.setdefault(f"angle_{_f}", 0)
st.session_state.setdefault("history", [])
st.session_state.setdefault("frozen", False)
st.session_state.setdefault("log", [])

if "hand" not in st.session_state or not hasattr(st.session_state.hand, "safety"):
    st.session_state.hand = RoboticHand()

hand = st.session_state.hand
visualizer = HandVisualizer()
manager = FileManager("data/gestures.json")


def log_event(message, level="inf"):
    """Append a timestamped entry to the on-screen event log."""
    st.session_state.log.append((datetime.now().strftime("%H:%M:%S"), level, message))
    del st.session_state.log[:-60]


def current_angles():
    return [f.angle for f in st.session_state.hand.fingers]


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------
def apply_gesture(name):
    st.session_state["_anim_from"] = current_angles()
    for finger, angle in zip(FINGERS, GESTURES[name]):
        st.session_state[f"angle_{finger}"] = angle
    st.session_state.pop("executed_message", None)
    st.session_state.pop("error_message", None)
    log_event(f"Preset gesture applied: {name}", "ok")


def execute_saved_gesture(name):
    saved = FileManager("data/gestures.json").load_gestures()
    st.session_state.pop("executed_message", None)
    st.session_state.pop("error_message", None)
    try:
        if name not in saved:
            raise ValueError("Gesture not found.")
        angles = saved[name]
        st.session_state.hand.safety.validate_gesture(angles)  # validate first
        st.session_state["_anim_from"] = current_angles()
        for finger, angle in zip(FINGERS, angles):
            st.session_state[f"angle_{finger}"] = angle
        st.session_state["executed_message"] = f"{name} executed successfully!"
        log_event(f"Saved gesture executed: {name}", "ok")
    except (TypeError, ValueError) as error:
        st.session_state["error_message"] = str(error)
        log_event(f"Execute failed: {error}", "err")


def toggle_freeze():
    st.session_state.frozen = not st.session_state.frozen
    log_event("Telemetry frozen" if st.session_state.frozen else "Telemetry resumed", "inf")


def clear_history():
    st.session_state.history = []
    log_event("Telemetry history cleared", "inf")


# ---------------------------------------------------------------------------
# Hand control / safety validation (single source of truth)
# ---------------------------------------------------------------------------
requested = [int(st.session_state[f"angle_{f}"]) for f in FINGERS]
safety_ok, safety_msg = True, None
try:
    hand.move_hand(requested)
except (TypeError, ValueError) as error:
    safety_ok, safety_msg = False, str(error)

# Always draw/report the last VALIDATED pose, never a rejected one.
angles = current_angles()

if not safety_ok and st.session_state.get("_last_fault") != safety_msg:
    log_event(f"Safety system rejected pose: {safety_msg}", "err")
st.session_state["_last_fault"] = None if safety_ok else safety_msg

if not st.session_state.frozen:
    hist = st.session_state.history
    if not hist or hist[-1] != angles:
        hist.append(list(angles))
        del hist[:-MAX_HISTORY]

active_gesture = next((n for n, a in GESTURES.items() if a == angles), None)


# ---------------------------------------------------------------------------
# Small HTML helpers
# ---------------------------------------------------------------------------
def chip(text, kind=""):
    return f'<span class="hx-chip {kind}"><span class="hx-dot"></span>{text}</span>'


def panel_title(num, title, sub=None):
    st.markdown(
        f'<div class="hx-panel"><div class="hx-num">{num}</div>'
        f'<div class="hx-ptitle">{title}</div></div>'
        + (f'<div class="hx-psub">{sub}</div>' if sub else ""),
        unsafe_allow_html=True,
    )


def finger_state(angle):
    return "Straight" if angle == 0 else "Bent" if angle == 90 else "Partially bent"


def hand_figure(frame_angles):
    fig = visualizer.create_hand(frame_angles)
    fig.update_layout(uirevision="hand-x", height=560)  # keep the user's camera
    return fig


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
safety_chip = (
    chip("Safety: Nominal", "ok") if safety_ok else chip("Safety: Fault", "bad")
)
st.markdown(
    f"""
<div class="hx-header">
  <div class="hx-brand">
    <div class="hx-logo">🖐️</div>
    <div>
      <div class="hx-title">PROJECT THING</div>
      <div class="hx-sub">ROBOTIC HAND · CONTROL &amp; TELEMETRY</div>
    </div>
  </div>
  <div class="hx-chips">
    {safety_chip}
    {chip("Pose: " + (active_gesture or "Custom"), "info")}
    {chip("Mode: Simulation")}
  </div>
</div>
""",
    unsafe_allow_html=True,
)

if not safety_ok:
    st.error(f"Safety System: {safety_msg}")
if "executed_message" in st.session_state:
    st.success(st.session_state.pop("executed_message"))
if "error_message" in st.session_state:
    st.error(st.session_state.pop("error_message"))

st.write("")

# ---------------------------------------------------------------------------
# Two-column layout, matching the reference:
#   left : [1] Hand Control   over  [2] 3D Visualization
#   right: [3] Telemetry      over  [4] Hand Status
# ---------------------------------------------------------------------------
left, right = st.columns([1, 1.1], gap="large")

with left:
    with st.container(border=True):
        panel_title(1, "Hand Control", "Pick a preset or fine-tune each finger")

        st.markdown('<div class="hx-label">Gesture presets</div>', unsafe_allow_html=True)
        g1, g2 = st.columns(2)
        for col, name in zip([g1, g2, g1, g2], GESTURES):
            col.button(
                f"{GESTURE_ICONS[name]}  {name}",
                key=f"gesture_{name}",
                on_click=apply_gesture,
                args=(name,),
                type="primary" if name == active_gesture else "secondary",
                **STRETCH,
            )

        st.markdown('<div class="hx-label">Finger positions (0° – 90°)</div>',
                    unsafe_allow_html=True)
        for finger in hand.fingers:
            st.slider(
                finger.name,
                min_value=0,
                max_value=90,
                format="%d°",
                key=f"angle_{finger.name}",
            )

    st.write("")
    with st.container(border=True):
        panel_title(2, "3D Visualization", "Drag to rotate · scroll to zoom")
        view_slot = st.empty()


with right:
    with st.container(border=True):
        panel_title(3, "Telemetry", "Joint angle history (°)")
        c1, c2, c3 = st.columns([1.2, 1, 1])
        window = c1.selectbox("X axis range (samples)", [25, 50, 100, 200],
                              index=1, label_visibility="visible")
        c2.write("")
        c2.button(
            "▶  Resume" if st.session_state.frozen else "⏸  Freeze",
            on_click=toggle_freeze,
            **STRETCH,
        )
        c3.write("")
        c3.button("🗑  Clear", on_click=clear_history, **STRETCH)

        hist = st.session_state.history[-window:] or [angles]
        xs = list(range(len(hist)))
        chart = go.Figure()
        for idx, name in enumerate(FINGERS):
            chart.add_trace(
                go.Scatter(
                    x=xs,
                    y=[h[idx] for h in hist],
                    name=name,
                    mode="lines",
                    line=dict(color=FINGER_COLORS[name], width=2.4, shape="hv"),
                )
            )
        chart.update_layout(
            height=300,
            margin=dict(l=8, r=8, t=8, b=8),
            paper_bgcolor="#0f141c",
            plot_bgcolor="#0b1019",
            font=dict(color="#9fb2cd", family="Inter, sans-serif", size=12),
            legend=dict(orientation="h", y=1.15, x=0),
            xaxis=dict(gridcolor="#18243a", zeroline=False, title="sample"),
            yaxis=dict(gridcolor="#18243a", zeroline=False, range=[-5, 100], title="angle (°)"),
            hovermode="x unified",
        )
        st.plotly_chart(chart, **STRETCH, key="telemetry_chart")
        if st.session_state.frozen:
            st.caption("⏸ Telemetry is frozen — new movements are not recorded.")

    st.write("")
    with st.container(border=True):
        panel_title(4, "Hand Status", "Live readout of each finger")

        header = "".join(f"<th>{n}</th>" for n in FINGERS)
        rows = {
            "Position (°)": [f"{a}" for a in angles],
            "Flexion": [f"{round(a / 90 * 100)}%" for a in angles],
            "Knuckle (MCP)": [],
            "Middle (PIP)": [],
            "Tip (DIP)": [],
            "State": [finger_state(a) for a in angles],
        }
        for name, a in zip(FINGERS, angles):
            if name == "Thumb":
                for key in ("Knuckle (MCP)", "Middle (PIP)", "Tip (DIP)"):
                    rows[key].append("—")
            else:
                mcp, pip, dip = HandVisualizer.finger_joint_angles(a)
                rows["Knuckle (MCP)"].append(f"{mcp:.0f}°")
                rows["Middle (PIP)"].append(f"{pip:.0f}°")
                rows["Tip (DIP)"].append(f"{dip:.0f}°")

        body = "".join(
            f'<tr><td class="rowname">{label}</td>'
            + "".join(f"<td>{v}</td>" for v in vals)
            + "</tr>"
            for label, vals in rows.items()
        )
        st.markdown(
            f'<table class="hx-table"><tr><th></th>{header}</tr>{body}</table>'
            '<div class="hx-note">Speed, motor current and PWM will appear here once a '
            "physical controller is connected.</div>",
            unsafe_allow_html=True,
        )

        st.write("")
        cards = st.columns(5)
        for col, name, a in zip(cards, FINGERS, angles):
            color = FINGER_COLORS[name]
            col.markdown(
                f'<div class="hx-fcard">'
                f'<div class="hx-fname" style="color:{color}">{name}</div>'
                f'<div class="hx-fval">{a}<small>°</small></div>'
                f'<div class="hx-bar"><span style="width:{a / 90 * 100:.0f}%;background:{color}"></span></div>'
                f'<div class="hx-state">{finger_state(a)}</div></div>',
                unsafe_allow_html=True,
            )


# Smooth transition between poses, then settle on the final validated pose.
anim_from = st.session_state.pop("_anim_from", None)
if anim_from and anim_from != angles:
    for step in range(1, ANIM_FRAMES + 1):
        t = step / ANIM_FRAMES
        t = t * t * (3 - 2 * t)  # smoothstep easing
        frame = [a + (b - a) * t for a, b in zip(anim_from, angles)]
        view_slot.plotly_chart(hand_figure(frame), **STRETCH,
                               key=f"hand_frame_{step}")
        time.sleep(ANIM_DELAY)
view_slot.plotly_chart(hand_figure(angles), **STRETCH, key="hand_final")


st.write("")

# ---------------------------------------------------------------------------
# Gesture library
# ---------------------------------------------------------------------------
with st.container(border=True):
    panel_title("★", "Gesture Library", "Save your own poses and replay them any time")
    tab_save, tab_run, tab_log = st.tabs(["💾  Save gesture", "▶  Saved gestures", "🧾  Event log"])

    with tab_save:
        s1, s2 = st.columns([2, 1])
        gesture_name = s1.text_input("Gesture name", placeholder="e.g. Rock Sign",
                                     key="gesture_name")
        s2.write("")
        s2.write("")
        if s2.button("Save current pose", type="primary", **STRETCH):
            name = gesture_name.strip()
            if name:
                manager.save_gesture(Gesture(name, [f.angle for f in hand.fingers]))
                log_event(f"Custom gesture saved: {name}", "ok")
                st.success(f"{name} saved successfully!")
            else:
                st.warning("Please enter a gesture name.")

    with tab_run:
        saved_gestures = manager.load_gestures()
        if saved_gestures:
            r1, r2 = st.columns([2, 1])
            selected = r1.selectbox("Choose a gesture", list(saved_gestures.keys()))
            r2.write("")
            r2.write("")
            r2.button("Execute gesture", on_click=execute_saved_gesture,
                      args=(selected,), type="primary", **STRETCH)
            try:
                st.caption("Angles: " + "  ·  ".join(
                    f"{n} {a}°" for n, a in zip(FINGERS, saved_gestures[selected])))
            except TypeError:
                pass
        else:
            st.info("No saved gestures yet — save one in the previous tab.")

    with tab_log:
        if st.session_state.log:
            css = {"ok": "ok", "err": "err", "inf": "inf"}
            lines = "".join(
                f'<div><span class="t">{t}</span> '
                f'<span class="{css[lv]}">●</span> {msg}</div>'
                for t, lv, msg in reversed(st.session_state.log[-25:])
            )
            st.markdown(f'<div class="hx-log">{lines}</div>', unsafe_allow_html=True)
        else:
            st.caption("No events yet.")

st.markdown(
    '<div class="hx-footer">Project Thing · Robotic Hand Simulator · Simulation mode</div>',
    unsafe_allow_html=True,
)