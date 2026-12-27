#!/usr/bin/env python3
"""Render original two-frame SVG diagrams for every exercise.

Each frame is built from body anchors — shoulder, hip, hand, foot — plus
optional second-side limbs and spine control point. Elbows and knees are solved
with two-bone inverse kinematics, so the figures stay proportionally correct
whatever the pose. Props are positioned from per-pose anchors and a motion
arrow on the end frame shows which joint travels and in which direction.

The artwork is authored for this repository (CC0, own work), so there is no
third-party licence to negotiate.

    uv run python .ai/tools/render_diagrams.py                  # render everything
    uv run python .ai/tools/render_diagrams.py --check          # fail if any is missing
    uv run python .ai/tools/render_diagrams.py --only push_up   # one exercise
"""

import argparse
import json
import math
import os
import sys
from xml.sax.saxutils import escape

FRAME_W = 240
FRAME_H = 220
GROUND = 196

L_UPPER_ARM = 26.0
L_FOREARM = 24.0
L_THIGH = 38.0
L_SHIN = 36.0
HEAD_R = 8.5
NECK = 5.0
MIN_ARM = 9.0
MIN_LEG = 12.0

INK = "#1f2933"
INK_SOFT = "#9aa5b1"
FAR = "#b8c2cc"
BODY = "#1f2933"
PROP = "#52606d"
ACCENT = "#c2410c"
GROUND_INK = "#e4e7eb"

FRONT_TORSO = "#486581"
FRONT_STROKE = "#243b53"
FRONT_LEFT = "#243b53"
FRONT_RIGHT = "#9fb3c8"

BACK_PROPS = ("bar", "pole", "rings", "dip_bars", "bench", "box", "wall", "mat")
FRONT_PROPS = ("band", "dumbbell", "kettlebell", "wheel", "rope", "barbell")


# --------------------------------------------------------------------------- #
# geometry


def _clamp(value, low=-1.0, high=1.0):
    return max(low, min(high, value))


def _mid(a, b):
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


def ik(anchor, target, l1, l2, bend):
    """Two-bone IK: return the joint between `anchor` and `target`.

    The joint is always placed at full segment length `l1` from the anchor and
    `l2` from the (reachable) target, so the drawn limb never stretches.
    """
    dx, dy = target[0] - anchor[0], target[1] - anchor[1]
    raw = math.hypot(dx, dy)
    distance = max(abs(l1 - l2) + 0.01, min(raw, l1 + l2 - 0.01))
    base = math.atan2(dy, dx)
    if bend == 0 or raw < 1e-6:
        return (anchor[0] + l1 * math.cos(base),
                anchor[1] + l1 * math.sin(base))
    cos_a = _clamp((l1 * l1 + distance * distance - l2 * l2) / (2 * l1 * distance))
    angle = base + bend * math.acos(cos_a)
    return (anchor[0] + l1 * math.cos(angle), anchor[1] + l1 * math.sin(angle))


_FACE = {
    "right": (1.0, 0.0),
    "left": (-1.0, 0.0),
    "up": (0.0, -1.0),
    "down": (0.0, 1.0),
    "front": (0.0, 0.0),
    "back": (0.0, 0.0),
}


def P(shoulder, hip, hand, foot, eb=1, kb=1, hand2=None, foot2=None,
      eb2=None, kb2=None, view="side", face="right", head=None, toe=None,
      toe2=None, shoulder2=None, hip2=None, anchors=None, spine=None,
      arrow=None, elbow=None, knee=None, elbow2=None, knee2=None):
    """Build one figure frame from anchors plus optional second-side limbs."""
    shoulder = tuple(shoulder)
    hip = tuple(hip)
    hand = tuple(hand)
    foot = tuple(foot)
    view = view or "side"
    face = face or "right"
    face_vec = _FACE.get(face, (1.0, 0.0))
    clamped = []

    def _reach(anchor, target, max_len, min_len, label, joint_toe=None):
        dx, dy = target[0] - anchor[0], target[1] - anchor[1]
        distance = math.hypot(dx, dy)
        if distance < 1e-6:
            return target, joint_toe
        if distance > max_len + 1e-6 or distance < min_len - 1e-6:
            wanted = min(max(distance, min_len), max_len)
            new = (anchor[0] + dx / distance * wanted,
                   anchor[1] + dy / distance * wanted)
            if joint_toe is not None:
                joint_toe = (joint_toe[0] + new[0] - target[0],
                             joint_toe[1] + new[1] - target[1])
            clamped.append(label)
            return new, joint_toe
        return target, joint_toe

    hand, _ = _reach(shoulder, hand, L_UPPER_ARM + L_FOREARM, MIN_ARM, "hand")
    foot, toe = _reach(hip, foot, L_THIGH + L_SHIN, MIN_LEG, "foot", toe)
    if shoulder2 is not None and hand2 is not None:
        hand2, _ = _reach(tuple(shoulder2), tuple(hand2),
                          L_UPPER_ARM + L_FOREARM, MIN_ARM, "hand2")
    else:
        hand2 = tuple(hand2) if hand2 is not None else None
    if hip2 is not None and foot2 is not None:
        foot2, toe2 = _reach(tuple(hip2), tuple(foot2),
                            L_THIGH + L_SHIN, MIN_LEG, "foot2", toe2)
    else:
        foot2 = tuple(foot2) if foot2 is not None else None

    torso_shoulder, torso_hip = shoulder, hip
    if view == "front":
        if shoulder2 is not None:
            torso_shoulder = _mid(shoulder, tuple(shoulder2))
        if hip2 is not None:
            torso_hip = _mid(hip, tuple(hip2))

    torso_x = torso_shoulder[0] - torso_hip[0]
    torso_y = torso_shoulder[1] - torso_hip[1]
    tlen = math.hypot(torso_x, torso_y) or 1.0
    ux, uy = torso_x / tlen, torso_y / tlen
    if head is None:
        head = (torso_shoulder[0] + ux * (HEAD_R + NECK),
                torso_shoulder[1] + uy * (HEAD_R + NECK))
    neck = (torso_shoulder[0] + ux * NECK * 0.6,
            torso_shoulder[1] + uy * NECK * 0.6)

    elbow = tuple(elbow) if elbow is not None else ik(
        shoulder, hand, L_UPPER_ARM, L_FOREARM, eb)
    knee = tuple(knee) if knee is not None else ik(
        hip, foot, L_THIGH, L_SHIN, kb)

    if toe is None:
        fx, fy = face_vec
        if fx != 0:
            toe = (foot[0] + fx * 11.0, min(GROUND - 1, foot[1] + 3.0))
        elif fy != 0:
            toe = (foot[0] + 6.0, min(GROUND - 1, foot[1] + 8.0))
        else:
            toe = (foot[0] + 11.0, foot[1] + 3.0)

    frame = {
        "shoulder": shoulder, "shoulder2": tuple(shoulder2) if shoulder2 else shoulder,
        "neck": neck, "hip": hip, "hip2": tuple(hip2) if hip2 else hip,
        "torso_shoulder": torso_shoulder, "torso_hip": torso_hip,
        "head": tuple(head), "head_r": HEAD_R, "hand": hand, "wrist": hand,
        "elbow": elbow, "foot": foot, "ankle": foot, "knee": knee,
        "toe": tuple(toe), "arms": [(elbow, hand)], "legs": [(knee, foot)],
        "view": view, "face": face, "face_vec": face_vec,
        "anchors": dict(anchors or {}), "spine": tuple(spine) if spine else None,
        "desc": "", "arrow": arrow, "clamped": clamped,
    }

    if hand2 is not None:
        hand2 = tuple(hand2)
        bend = eb if eb2 is None else eb2
        sh2 = frame["shoulder2"]
        joint2 = tuple(elbow2) if elbow2 is not None else ik(
            sh2, hand2, L_UPPER_ARM, L_FOREARM, bend)
        frame["arms"].append((joint2, hand2))
    if foot2 is not None:
        foot2 = tuple(foot2)
        bend = kb if kb2 is None else kb2
        hp2 = frame["hip2"]
        t2 = tuple(toe2) if toe2 is not None else (
            foot2[0] + (11.0 if face_vec[0] >= 0 else -11.0),
            min(GROUND - 1, foot2[1] + 3.0))
        joint2 = tuple(knee2) if knee2 is not None else ik(
            hp2, foot2, L_THIGH, L_SHIN, bend)
        frame["legs"].append((joint2, foot2))
        frame["toe2"] = t2
    return frame


def pose(shoulder, hip, hand, foot, elbow_bend=1, knee_bend=1, **kw):
    """Backwards-compatible alias of `P`."""
    return P(shoulder, hip, hand, foot, eb=elbow_bend, kb=knee_bend, **kw)


def V(desc, start, end, arrow=None):
    for frame in (start, end):
        frame["desc"] = desc
    if arrow is not None:
        end["arrow"] = arrow
    return (start, end)


# --------------------------------------------------------------------------- #
# pose library


def stand(hand=(132, 110), foot=(118, 192), toe=(130, 195), eb=0, kb=0, **kw):
    return P((118, 66), (118, 118), hand, foot, eb=eb, kb=kb, toe=toe, **kw)


def pullup_frames(desc, end_shoulder=(118, 40), end_hip=(118, 92),
                  end_foot=(118, 165), end_eb=1, start_eb=0,
                  end_toe=None):
    bar = (46, 14, 196)
    start = P((118, 63), (118, 115), (118, 14), (118, 188),
              eb=start_eb, kb=0, face="right", toe=(127, 191),
              anchors={"bar": bar, "band": (150, 186)})
    if end_toe is None:
        end_toe = (end_foot[0] + 9, end_foot[1] + 3)
    end = P(end_shoulder, end_hip, (118, 14), end_foot,
            eb=end_eb, kb=0, face="right", toe=tuple(end_toe),
            anchors={"bar": bar, "band": (150, 186)})
    return V(desc, start, end)


def plank_pose(desc, shoulder=(74, 162), hip=(130, 166), hand=(98, 190),
               foot=(194, 174), toe=(202, 190), eb=1, kb=0,
               end_shoulder=None, end_hip=None, end_hand=None, end_foot=None,
               end_toe=None, face="down", **kw):
    start = P(shoulder, hip, hand, foot, eb=eb, kb=kb, face=face, toe=toe, **kw)
    end = P(end_shoulder or shoulder, end_hip or hip, end_hand or hand,
            end_foot or foot, eb=eb, kb=kb, face=face,
            toe=end_toe or toe, **kw)
    return V(desc, start, end)


def lunge_frames(desc, front=(160, 154), hip=(120, 146), shoulder=(116, 94),
                 back_foot=(70, 174), back_toe=(80, 188), anchors=None):
    start = stand()
    end = P(shoulder, hip, (130, 126), front, eb=1, kb=-1, face="right",
            toe=(front[0] + 12, 193), foot2=back_foot, kb2=-1,
            toe2=back_toe, anchors=anchors)
    return V(desc, start, end)


POSES = {
    # --- horizontal push -------------------------------------------------- #
    "floor": V(
        "Hands under the shoulders, body in one straight line; lower the chest to the floor and press back up.",
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190)),
        P((72, 166), (124, 172), (72, 190), (190, 178), eb=-1, kb=0,
          face="down", toe=(198, 190)),
    ),
    "knee": V(
        "Knees on the floor, hands under the shoulders; lower the chest toward the floor and press up.",
        P((80, 142), (128, 162), (78, 190), (192, 188), eb=0, kb=1,
          face="down", toe=(198, 190)),
        P((80, 162), (128, 170), (78, 190), (192, 188), eb=-1, kb=1,
          face="down", toe=(198, 190)),
    ),
    "incline": V(
        "Hands on a bench, feet on the floor; lower the chest to the bench edge and press back up.",
        P((82, 106), (132, 126), (82, 152), (188, 172), eb=0, kb=0,
          face="down", toe=(196, 184),
          anchors={"bench": (48, 154, 154)}),
        P((82, 128), (132, 138), (82, 152), (188, 176), eb=-1, kb=0,
          face="down", toe=(196, 188),
          anchors={"bench": (48, 154, 154)}),
    ),
    "decline": V(
        "Feet on a bench, hands on the floor; lower the chest toward the floor and press back up.",
        P((76, 144), (128, 128), (76, 190), (190, 114), eb=0, kb=1,
          face="down", toe=(202, 122), anchors={"bench": (154, 124, 228)}),
        P((76, 166), (128, 142), (76, 190), (190, 114), eb=-1, kb=1,
          face="down", toe=(202, 122), anchors={"bench": (154, 124, 228)}),
    ),
    "knee_plank": V(
        "Forearms under the shoulders with the knees on the floor behind the hips; hold a straight line from knees to head.",
        P((74, 164), (116, 172), (98, 190), (184, 190), eb=1, kb=1,
          face="down", toe=(196, 188)),
        P((74, 165), (116, 173), (98, 190), (184, 190), eb=1, kb=1,
          face="down", toe=(196, 188)),
    ),
    "wall": V(
        "Stand facing the wall with the hands at shoulder height; bend the elbows to bring the chest toward the wall.",
        P((116, 66), (118, 118), (162, 80), (118, 190), eb=0, kb=0,
          face="right", toe=(130, 193), anchors={"wall": 166}),
        P((134, 72), (128, 124), (162, 82), (118, 190), eb=1, kb=1,
          face="right", toe=(130, 193), anchors={"wall": 166}),
    ),
    "pike": V(
        "Hips high in an inverted V, hands on the floor; bend the elbows and lower the crown toward the floor.",
        P((100, 142), (148, 112), (94, 190), (178, 174), eb=0, kb=0,
          face="down", toe=(186, 184), spine=(126, 124)),
        P((116, 156), (148, 112), (94, 190), (178, 174), eb=1, kb=0,
          face="down", toe=(186, 184), spine=(128, 132)),
    ),
    "archer": V(
        "Wide hands on the floor; bend one arm and shift the chest over that hand while the other arm stays straight.",
        P((78, 144), (132, 150), (74, 190), (196, 178), eb=0, kb=0,
          face="down", toe=(204, 192), hand2=(100, 188), eb2=0),
        P((88, 164), (140, 170), (74, 190), (206, 182), eb=1, kb=0,
          face="down", toe=(214, 192), hand2=(132, 186), eb2=0),
    ),
    "one_arm": V(
        "One hand under the chest, the other behind the back; lower and press with the working arm.",
        P((82, 142), (132, 148), (82, 190), (196, 176), eb=0, kb=0,
          face="down", toe=(204, 190), hand2=(112, 150), eb2=1),
        P((82, 164), (132, 168), (82, 190), (198, 180), eb=-1, kb=0,
          face="down", toe=(206, 190), hand2=(112, 162), eb2=1),
    ),
    "planche": V(
        "Hands on the floor below the hips, body horizontal; lean the shoulders forward over the hands and hold.",
        P((86, 140), (142, 138), (86, 189), (214, 132), eb=0, kb=0,
          face="down", toe=(222, 124), kb2=0),
        P((88, 144), (144, 140), (86, 189), (214, 134), eb=0, kb=0,
          face="down", toe=(222, 126)),
    ),
    "pseudo_planche": V(
        "Hands on the floor behind the shoulders, body in a straight line on the toes; lower the chest and press back up.",
        P((92, 144), (142, 158), (104, 190), (206, 182), eb=0, kb=0,
          face="down", toe=(214, 192)),
        P((92, 166), (140, 174), (104, 190), (206, 182), eb=-1, kb=0,
          face="down", toe=(214, 192)),
    ),
    "clap": V(
        "Explosive push-up: drive the chest off the floor and bring the hands together before landing.",
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190)),
        P((74, 130), (126, 138), (88, 168), (190, 164), eb=1, kb=0,
          face="down", toe=(198, 178), hand2=(89, 169), eb2=1),
    ),
    "hindu": V(
        "Push-up with the hips rising as the chest dips: sweep the head between the hands and back up.",
        P((100, 142), (148, 112), (94, 190), (178, 174), eb=0, kb=0,
          face="down", toe=(186, 184), spine=(126, 124)),
        P((104, 138), (140, 182), (104, 187), (206, 188), eb=0, kb=0,
          face="down", toe=(216, 188), spine=(122, 164)),
    ),
    "spiderman": V(
        "Push-up with one knee drawn forward toward the elbow, then return to plank.",
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190)),
        P((72, 168), (124, 174), (72, 190), (140, 172), eb=-1, kb=-1,
          face="down", toe=(150, 182), foot2=(190, 178), kb2=0, toe2=(198, 190)),
    ),
    "shoulder_tap": V(
        "High plank on straight arms; lift one hand and tap the opposite shoulder without rocking the hips.",
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190)),
        P((72, 142), (124, 148), (92, 160), (190, 174), eb=1, kb=0,
          face="down", toe=(198, 190)),
    ),
    "supine_press": V(
        "Lying on a bench with feet planted, lower the weights to chest level and press them straight up.",
        P((84, 146), (136, 150), (84, 96), (176, 186), eb=0, kb=-1,
          face="up", toe=(188, 190), anchors={"bench": (56, 152, 156)}),
        P((84, 146), (136, 150), (108, 126), (176, 186), eb=1, kb=-1,
          face="up", toe=(188, 190), anchors={"bench": (56, 152, 156)}),
    ),
    "floor_press": V(
        "Lying on the floor with knees bent, lower the weights to the chest and press them straight up.",
        P((84, 178), (136, 182), (84, 130), (172, 188), eb=0, kb=-1,
          face="up", toe=(184, 190)),
        P((84, 178), (136, 182), (106, 160), (172, 188), eb=1, kb=-1,
          face="up", toe=(184, 190)),
    ),
    "supine_fly": V(
        "Lying down with weights above the chest, open the straight arms out to the sides and bring them back together.",
        P((84, 148), (136, 152), (84, 100), (172, 186), eb=0, kb=-1,
          face="up", toe=(184, 189), hand2=(92, 99), eb2=0,
          anchors={"bench": (56, 154, 156)}),
        P((84, 148), (136, 152), (128, 128), (172, 186), eb=1, kb=-1,
          face="up", toe=(184, 189), hand2=(120, 124), eb2=1,
          anchors={"bench": (56, 154, 156)}),
    ),
    "band_press": V(
        "Band wrapped around the back with the ends at chest height; press forward until the arms are straight, then return slowly.",
        stand(hand=(128, 82), hand2=(136, 84), eb=1, eb2=1,
              anchors={"band": (92, 84)}),
        stand(hand=(165, 80), hand2=(164, 84), eb=0, eb2=0,
              anchors={"band": (92, 84)}),
    ),

    # --- vertical push ---------------------------------------------------- #
    "press": V(
        "Standing tall with weights at shoulder height; press them straight overhead and lower under control.",
        stand(hand=(130, 78), eb=1),
        stand(hand=(130, 20), eb=0),
    ),
    "push_press": V(
        "Dip the knees slightly, then drive with the legs and press the weights overhead.",
        P((118, 80), (118, 130), (132, 92), (118, 192), eb=1, kb=1,
          face="right", toe=(130, 195)),
        stand(hand=(130, 18), eb=0),
    ),
    "pike_elevated": V(
        "Feet on a bench in an inverted V, hands on the floor; lower the crown toward the floor and press back up.",
        P((100, 142), (148, 112), (94, 190), (206, 148), eb=0, kb=0,
          face="down", toe=(216, 146), spine=(126, 124),
          anchors={"bench": (178, 152, 236)}),
        P((116, 156), (148, 112), (94, 190), (206, 148), eb=1, kb=0,
          face="down", toe=(216, 146), spine=(128, 132),
          anchors={"bench": (178, 152, 236)}),
    ),
    "pike_push_up": V(
        "Hips high in an inverted V, hands on the floor; lower the crown toward the floor and press back up.",
        P((100, 142), (148, 112), (94, 190), (178, 174), eb=0, kb=0,
          face="down", toe=(186, 184), spine=(126, 124)),
        P((116, 156), (148, 112), (94, 190), (178, 174), eb=1, kb=0,
          face="down", toe=(186, 184), spine=(128, 132)),
    ),
    "dip": V(
        "Support on the bars with straight arms; bend the elbows to lower the body, then press back up.",
        P((118, 93), (122, 142), (104, 140), (146, 168), eb=0, kb=1,
          face="right", toe=(158, 178), hand2=(132, 140), eb2=0,
          anchors={"dip_bars": (88, 140, 148)}),
        P((118, 118), (126, 164), (104, 140), (152, 184), eb=-1, kb=1,
          face="right", toe=(164, 188), hand2=(132, 140), eb2=-1,
          anchors={"dip_bars": (88, 140, 148)}),
    ),
    "bench_dip": V(
        "Hands on the bench behind the hips, legs extended forward; bend the elbows to lower, then press up.",
        P((108, 112), (158, 138), (80, 152), (206, 190), eb=0, kb=0,
          face="right", toe=(218, 192), anchors={"bench": (50, 152, 108)}),
        P((108, 140), (156, 162), (80, 152), (206, 190), eb=-1, kb=1,
          face="right", toe=(218, 192), anchors={"bench": (50, 152, 108)}),
    ),
    "handstand": V(
        "Inverted on straight arms; bend the elbows to lower the head toward the floor and press back up.",
        P((118, 136), (118, 84), (118, 186), (118, 10), eb=0, kb=0,
          face="down", toe=(110, 4), toe2=(126, 4)),
        P((118, 158), (118, 106), (118, 186), (118, 32), eb=1, kb=0,
          face="down", toe=(110, 26)),
    ),
    "handstand_h": V(
        "Balanced upside down on straight arms, body stacked over the hands, ribs down and legs together.",
        P((118, 136), (118, 84), (118, 186), (118, 10), eb=0, kb=0,
          face="down", toe=(110, 4), toe2=(126, 4)),
        P((118, 137), (118, 85), (118, 186), (118, 11), eb=0, kb=0,
          face="down", toe=(110, 5), toe2=(126, 5)),
    ),
    "wall_handstand": V(
        "Hands on the floor with the heels resting against a wall; hold the straight-arm handstand.",
        P((134, 136), (134, 84), (134, 186), (176, 24), eb=0, kb=0,
          face="down", toe=(168, 16), anchors={"wall": 184}),
        P((134, 137), (134, 85), (134, 186), (176, 25), eb=0, kb=0,
          face="down", toe=(168, 17), anchors={"wall": 184}),
    ),
    "wall_walk": V(
        "Walk the feet up the wall and the hands in toward the wall until the body is stacked in a handstand.",
        P((134, 140), (156, 92), (134, 188), (180, 130), eb=0, kb=1,
          face="down", toe=(186, 124), anchors={"wall": 186}),
        P((134, 136), (134, 84), (134, 186), (176, 24), eb=0, kb=0,
          face="down", toe=(168, 16), anchors={"wall": 184}),
    ),
    "wall_handstand_push_up": V(
        "Feet against the wall, hands on the floor; bend the elbows to lower the head and press back up.",
        P((134, 136), (134, 84), (134, 186), (176, 24), eb=0, kb=0,
          face="down", toe=(168, 16), anchors={"wall": 184}),
        P((134, 158), (134, 106), (134, 186), (174, 44), eb=1, kb=0,
          face="down", toe=(166, 36), anchors={"wall": 184}),
    ),

    # --- horizontal pull -------------------------------------------------- #
    "bent_over": V(
        "Hinged forward with a flat back; pull the weight to the ribs, squeeze, and lower under control.",
        P((86, 98), (132, 116), (88, 147), (124, 184), eb=0, kb=1,
          face="right", toe=(134, 190), hand2=(90, 147), eb2=0),
        P((86, 98), (132, 116), (112, 114), (124, 184), eb=1, kb=1,
          face="right", toe=(134, 190), hand2=(90, 147), eb2=0),
    ),
    "band_row": V(
        "Seated with the legs out and the band anchored at waist height; row the handles to the ribs and extend slowly.",
        P((130, 130), (120, 182), (178, 138), (192, 184), eb=0, kb=0,
          face="right", toe=(201, 175), hand2=(176, 136), eb2=0,
          anchors={"band": (226, 144)}),
        P((130, 130), (120, 182), (144, 152), (192, 184), eb=1, kb=0,
          face="right", toe=(201, 175), hand2=(142, 150), eb2=1,
          anchors={"band": (226, 144)}),
    ),
    "chest_fly_band": V(
        "Band anchored behind the back at chest height; hold it wide with the arms out, then bring the hands together in front of the chest.",
        P((105, 66), (110, 118), (60, 84), (104, 190), eb=0, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(176, 84), eb2=0, foot2=(132, 190),
          kb2=0, toe2=(132, 193)),
        P((105, 66), (110, 118), (114, 92), (104, 190), eb=1, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(122, 92), eb2=1, foot2=(132, 190),
          kb2=0, toe2=(132, 193)),
    ),
    "face_pull": V(
        "Band anchored at face height; pull the handles to the forehead with high elbows, ending with the hands beside the ears.",
        P((118, 66), (118, 118), (164, 64), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(164, 68), eb2=0,
          anchors={"band": (222, 64)}),
        P((118, 66), (118, 118), (130, 54), (118, 192), eb=-1, kb=0,
          face="right", toe=(130, 195), hand2=(128, 58), eb2=-1,
          anchors={"band": (222, 64)}),
    ),
    "pull_apart": V(
        "Hold the band at shoulder height with straight arms and shoulder-width hands; pull it apart and return with control.",
        P((118, 66), (118, 118), (164, 66), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(164, 70), eb2=0),
        P((118, 66), (118, 118), (72, 68), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(166, 72), eb2=0),
    ),
    "inverted": V(
        "Bar at chest height, body straight with heels on the floor; pull the chest to the bar and lower.",
        P((86, 138), (138, 144), (86, 89), (204, 174), eb=0, kb=0,
          face="up", toe=(212, 188), anchors={"bar": (46, 88, 200)}),
        P((98, 110), (144, 140), (86, 90), (204, 174), eb=-1, kb=0,
          face="up", toe=(212, 188), anchors={"bar": (46, 88, 200)}),
    ),
    "inverted_elevated": V(
        "Bar at chest height, feet on a bench; pull the chest to the bar and lower under control.",
        P((86, 136), (138, 141), (86, 87), (208, 152), eb=0, kb=0,
          face="up", toe=(218, 150), anchors={"bar": (46, 88, 200),
                                              "bench": (176, 156, 236)}),
        P((98, 108), (144, 128), (86, 90), (208, 152), eb=-1, kb=0,
          face="up", toe=(218, 150), anchors={"bar": (46, 88, 200),
                                              "bench": (176, 156, 236)}),
    ),

    # --- vertical pull ---------------------------------------------------- #
    "pull_up": pullup_frames(
        "Hang from the bar with straight arms; pull the chest to the bar and lower with control."),
    "chin_up": pullup_frames(
        "Hang from the bar with an underhand grip; pull the chin over the bar and lower slowly."),
    "wide_pull_up": pullup_frames(
        "Hang with a wide overhand grip; pull the chest to the bar and lower under control."),
    "close_chin_up": pullup_frames(
        "Hang with a close underhand grip; pull the chest to the bar and lower slowly."),
    "chest_to_bar": pullup_frames(
        "Pull hard until the chest touches the bar, then lower all the way to a dead hang.",
        end_shoulder=(118, 34), end_hip=(118, 86), end_foot=(118, 159), end_eb=1),
    "l_sit_pull_up": pullup_frames(
        "Pull up while holding the legs straight out in front, then lower to the L-sit hang.",
        end_shoulder=(118, 40), end_hip=(118, 92), end_foot=(190, 92), end_eb=1,
        end_toe=(198, 82)),
    "negative_pull_up": V(
        "Start with the chin at the bar and lower as slowly as possible to a full hang.",
        P((118, 40), (118, 92), (118, 14), (118, 165), eb=1, kb=0,
          face="right", toe=(127, 168), anchors={"bar": (46, 14, 196)}),
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
    ),
    "muscle_up": V(
        "Pull the chest over the bar, then roll the elbows down and press to lock out above it.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 40), (118, 86), (118, 14), (148, 88), eb=1, kb=-1,
          face="right", toe=(156, 94), anchors={"bar": (46, 14, 196)}),
    ),
    "explosive_pull_up": V(
        "Pull up explosively so the hands leave the bar briefly, then catch and lower under control.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 36), (118, 88), (118, 10), (118, 161), eb=1, kb=0,
          face="right", toe=(127, 164), anchors={"bar": (46, 14, 196)}),
    ),
    "archer_pull_up": V(
        "Wide grip on the bar; bend one arm to pull toward that hand while the other arm stays straight.",
        P((118, 63), (118, 115), (110, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), hand2=(124, 14), eb2=0,
          anchors={"bar": (46, 14, 196)}),
        P((108, 44), (112, 96), (110, 14), (116, 169), eb=1, kb=0,
          face="right", toe=(125, 172), hand2=(146, 14), eb2=0,
          anchors={"bar": (46, 14, 196)}),
    ),
    "one_arm_pull_up": V(
        "One hand on the bar, the other behind the back; pull up until the chin clears the bar.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), hand2=(132, 86), eb2=1,
          anchors={"bar": (46, 14, 196)}),
        P((118, 40), (118, 92), (118, 14), (118, 165), eb=1, kb=0,
          face="right", toe=(127, 168), hand2=(132, 86), eb2=1,
          anchors={"bar": (46, 14, 196)}),
    ),
    "hang": V(
        "Hang from the bar with straight arms and the body long, feet off the floor.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 63.5), (118, 115.5), (118, 14), (118, 188.5), eb=0, kb=0,
          face="right", toe=(127, 191.5), anchors={"bar": (46, 14, 196)}),
    ),
    "active_hang": V(
        "Hang from the bar and lift the chest by drawing the shoulder blades down without bending the arms.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 61), (118, 113), (118, 14), (118, 186), eb=0, kb=0,
          face="right", toe=(127, 189), anchors={"bar": (46, 14, 196)}),
        arrow=((146, 100), (146, 74)),
    ),
    "band_pulldown": V(
        "Kneel under a high anchor with the arms overhead; pull the handles down to the ribs with the chest up and ribs down.",
        P((118, 100), (122, 152), (132, 56), (158, 188), eb=0, kb=1,
          face="right", toe=(170, 186), hand2=(136, 58), eb2=0,
          anchors={"band": (118, 10)}),
        P((118, 100), (122, 152), (134, 112), (158, 188), eb=1, kb=1,
          face="right", toe=(170, 186), hand2=(136, 114), eb2=1,
          anchors={"band": (118, 10)}),
    ),
    "ring_hang": V(
        "Hang from the rings with straight arms, rings pressed close and the body long.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"rings": (118, 4, 118)}),
        P((118, 63.5), (118, 115.5), (118, 14), (118, 188.5), eb=0, kb=0,
          face="right", toe=(127, 191.5), anchors={"rings": (118, 4, 118)}),
    ),

    # --- squat ------------------------------------------------------------ #
    "bodyweight": V(
        "Stand tall, then sit the hips back and down with the chest up, and drive through the whole foot to stand.",
        stand(),
        P((116, 98), (128, 150), (164, 104), (118, 192), eb=0, kb=-1,
          face="right", toe=(130, 195)),
    ),
    "band_squat": V(
        "Stand on the band with the ends at the shoulders; squat to parallel with a tall chest and knees pushed out.",
        stand(hand=(132, 78), eb=1, hand2=(138, 80), eb2=1,
              anchors={"band": (118, 190)}),
        P((116, 98), (128, 150), (128, 108), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), hand2=(134, 110), eb2=1,
          anchors={"band": (118, 190)}),
    ),
    "loaded": V(
        "Hold the weight at the chest, sit the hips back and down, then drive up to standing.",
        stand(hand=(132, 88), eb=1),
        P((116, 98), (128, 150), (128, 108), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
    ),
    "box_squat": V(
        "Lower the hips back to sit lightly on the box, then stand back up through the whole foot.",
        stand(),
        P((114, 98), (128, 146), (148, 112), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), anchors={"box": (100, 150, 178)}),
    ),
    "wall_sit": V(
        "Back flat against the wall, thighs parallel to the floor and shins vertical; hold.",
        P((78, 102), (80, 154), (96, 148), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), anchors={"wall": 62}),
        P((78, 103), (80, 155), (96, 149), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), anchors={"wall": 62}),
    ),
    "single_leg": V(
        "Squat down on one leg with the other leg extended forward, then stand back up on that leg.",
        stand(),
        P((110, 100), (126, 150), (158, 106), (118, 192), eb=0, kb=-1,
          face="right", toe=(130, 195), foot2=(196, 136), kb2=0,
          toe2=(202, 128)),
    ),
    "shrimp": V(
        "Squat down on one leg while the other knee lowers toward the floor, then stand back up.",
        stand(),
        P((112, 104), (126, 154), (158, 108), (118, 192), eb=0, kb=-1,
          face="right", toe=(130, 195), foot2=(150, 176), kb2=1,
          toe2=(160, 184)),
    ),
    "lateral": V(
        "Stand wide, shift the hips over one bent leg while the other stays straight, then push back to centre.",
        P((105, 66), (110, 118), (112, 90), (104, 190), eb=1, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(124, 90), eb2=1, foot2=(132, 190),
          kb2=0, toe2=(132, 193)),
        P((85, 96), (90, 148), (94, 122), (64, 190), eb=1, kb=1,
          view="front", face="front", toe=(64, 193), shoulder2=(111, 96),
          hip2=(106, 148), hand2=(106, 122), eb2=1, foot2=(164, 190),
          kb2=0, toe2=(174, 192)),
    ),

    # --- lunge ------------------------------------------------------------ #
    "split_lunge": lunge_frames(
        "Step into a split stance and lower the back knee toward the floor, keeping the front shin vertical.",
    ),
    "reverse_lunge": lunge_frames(
        "Step backward into a lunge, lower the back knee, then push through the front foot to return."),
    "walking_lunge": lunge_frames(
        "Step forward into a lunge and drive up onto the front leg to step into the next rep."),
    "bulgarian": lunge_frames(
        "Rear foot on a bench, front foot planted; lower the back knee and drive up through the front leg.",
        anchors={"bench": (34, 156, 96)},
    ),
    "step_up": V(
        "Place one foot on the box and drive through it to stand tall on the box, then lower under control.",
        P((118, 66), (118, 118), (124, 114), (110, 190), eb=1, kb=0,
          face="right", toe=(122, 193), anchors={"box": (124, 150, 196)}),
        P((134, 64), (140, 116), (146, 112), (150, 148), eb=1, kb=-1,
          face="right", toe=(162, 150), foot2=(108, 176), kb2=1,
          toe2=(120, 178), anchors={"box": (124, 150, 196)}),
    ),
    "skater": V(
        "Push off one leg into a lateral bound, land softly on the other leg and hold the balance.",
        P((114, 92), (126, 142), (138, 106), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), foot2=(190, 140), kb2=-1,
          toe2=(198, 146)),
        P((110, 62), (112, 108), (140, 82), (150, 152), eb=1, kb=1,
          face="right", toe=(160, 164), foot2=(64, 160), kb2=1,
          toe2=(56, 166)),
    ),

    "skater_squat": V(
        "Stand on one leg, reach the other back to tap the floor as a counterweight and lower the hips, then stand up.",
        stand(),
        P((110, 102), (128, 152), (156, 106), (118, 192), eb=0, kb=-1,
          face="right", toe=(130, 195), foot2=(190, 188), kb2=0,
          toe2=(202, 186)),
    ),

    # --- hinge ------------------------------------------------------------ #
    "rdl": V(
        "Stand tall with the weight at the thighs; push the hips back and slide the weight down the legs, then stand up.",
        stand(hand=(128, 114), eb=0),
        P((98, 96), (140, 120), (102, 144), (124, 190), eb=0, kb=1,
          face="right", toe=(136, 193)),
    ),
    "single_leg_rdl": V(
        "Hinge forward on one leg as the other lifts straight behind, keeping a long line from head to heel.",
        stand(hand=(128, 114), eb=0),
        P((98, 96), (140, 120), (102, 144), (124, 190), eb=0, kb=1,
          face="right", toe=(136, 193), foot2=(208, 130), kb2=0,
          toe2=(218, 126)),
    ),
    "good_morning": V(
        "With the load across the shoulders, push the hips back and hinge forward until the torso is near parallel.",
        stand(hand=(132, 76), eb=1, hand2=(140, 78), eb2=1,
              anchors={"band": (118, 190)}),
        P((98, 96), (140, 120), (116, 76), (124, 190), eb=1, kb=1,
          face="right", toe=(136, 193), hand2=(124, 78), eb2=1,
          anchors={"band": (118, 190)}),
    ),
    "deadlift": V(
        "Hinge down and grip the bell on the floor; drive through the floor to stand tall with a neutral spine.",
        P((86, 126), (136, 132), (104, 172), (120, 190), eb=0, kb=1,
          face="right", toe=(132, 193)),
        stand(hand=(124, 114), eb=0),
    ),
    "swing": V(
        "Hike the bell back between the legs, then explode the hips forward to swing it to chest height.",
        P((96, 96), (138, 120), (112, 142), (120, 190), eb=1, kb=1,
          face="right", toe=(132, 193)),
        stand(hand=(166, 68), eb=0),
    ),
    "clean": V(
        "Hike the bell back, then pull it close and catch it in the front rack at the shoulders.",
        P((96, 96), (138, 120), (112, 142), (120, 190), eb=1, kb=1,
          face="right", toe=(132, 193)),
        stand(hand=(132, 74), eb=1),
    ),
    "snatch": V(
        "Hike the weight back, then drive the hips and pull it overhead in one smooth motion.",
        P((96, 96), (138, 120), (112, 142), (120, 190), eb=1, kb=1,
          face="right", toe=(132, 193)),
        stand(hand=(130, 18), eb=0),
    ),
    "thruster": V(
        "Squat with the weights at the shoulders, then drive up and press them overhead in one flow.",
        P((116, 98), (128, 150), (132, 104), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
        stand(hand=(130, 18), eb=0),
    ),
    "bridge": V(
        "Lie on the back with knees bent and feet flat; squeeze the glutes to lift the hips, then lower slowly.",
        P((78, 180), (130, 182), (124, 190), (152, 188), eb=0, kb=-1,
          face="up", toe=(164, 190), anchors={}),
        P((80, 180), (130, 156), (126, 190), (152, 188), eb=0, kb=-1,
          face="up", toe=(164, 190)),
    ),
    "bridge_march": V(
        "Hold a glute bridge and lift one foot off the floor without letting the hips drop.",
        P((80, 180), (130, 156), (126, 190), (152, 188), eb=0, kb=-1,
          face="up", toe=(164, 190)),
        P((80, 182), (130, 158), (126, 192), (152, 188), eb=0, kb=-1,
          face="up", toe=(164, 190), foot2=(176, 122), kb2=1,
          toe2=(184, 114)),
    ),
    "hip_thrust": V(
        "Upper back on a bench, feet planted; drive the hips up until the body is level, then lower.",
        P((84, 146), (128, 170), (128, 160), (152, 188), eb=1, kb=-1,
          face="up", toe=(164, 191), anchors={"bench": (54, 150, 120)}),
        P((84, 146), (128, 150), (128, 140), (152, 188), eb=1, kb=-1,
          face="up", toe=(164, 191), anchors={"bench": (54, 150, 120)}),
    ),
    "nordic": V(
        "Kneel with the ankles anchored; lower the torso forward as slowly as possible, then pull back up.",
        P((118, 100), (118, 152), (132, 120), (154, 188), eb=1, kb=1,
          face="right", toe=(166, 182)),
        P((164, 124), (118, 152), (210, 142), (154, 188), eb=0, kb=1,
          face="down", toe=(166, 182)),
    ),
    "back_extension": V(
        "Face down with the hips supported; lift the chest and arms, pause, then lower with control.",
        P((78, 186), (128, 184), (30, 184), (196, 188), eb=0, kb=0,
          face="down", toe=(206, 190)),
        P((76, 164), (128, 184), (28, 158), (196, 188), eb=0, kb=0,
          face="down", toe=(206, 190)),
    ),
    "reverse_hyper": V(
        "Face down with the chest supported; lift the straight legs behind, pause, then lower slowly.",
        P((76, 184), (128, 184), (28, 184), (196, 184), eb=0, kb=0,
          face="down", toe=(206, 182)),
        P((76, 184), (128, 184), (28, 184), (194, 156), eb=0, kb=0,
          face="down", toe=(204, 150)),
    ),
    "kickback": V(
        "Stand tall holding a wall with the band around the ankles; kick one straight leg back and slightly up, then return.",
        P((110, 66), (116, 118), (144, 102), (112, 190), eb=0, kb=0,
          face="right", toe=(124, 193), foot2=(104, 190), kb2=0,
          toe2=(116, 192),
          anchors={"wall": 150, "band_loop": ((104, 186), (122, 188))}),
        P((110, 66), (116, 118), (144, 102), (112, 190), eb=0, kb=0,
          face="right", toe=(124, 193), foot2=(54, 152), kb2=0,
          toe2=(44, 160),
          anchors={"wall": 150, "band_loop": ((112, 186), (58, 156))}),
    ),

    # --- carry ------------------------------------------------------------ #
    "farmers": V(
        "Stand tall with a weight in each hand and walk with short, controlled steps.",
        P((118, 66), (118, 118), (124, 114), (134, 190), eb=0, kb=0,
          face="right", toe=(146, 193), hand2=(134, 114), eb2=0,
          foot2=(100, 186), kb2=0, toe2=(112, 189)),
        P((118, 66), (118, 118), (124, 114), (104, 190), eb=0, kb=0,
          face="right", toe=(116, 193), hand2=(134, 114), eb2=0,
          foot2=(136, 186), kb2=0, toe2=(148, 189)),
    ),
    "suitcase": V(
        "Carry one heavy weight at the side while keeping the torso tall and resisting the side bend.",
        P((114, 64), (120, 118), (118, 112), (134, 190), eb=0, kb=0,
          face="right", toe=(146, 193), hand2=(142, 102), eb2=1,
          foot2=(100, 186), kb2=0, toe2=(112, 189)),
        P((114, 64), (120, 118), (118, 112), (104, 190), eb=0, kb=0,
          face="right", toe=(116, 193), hand2=(142, 102), eb2=1,
          foot2=(136, 186), kb2=0, toe2=(148, 189)),
    ),
    "rack": V(
        "Hold a bell in each front rack at the shoulders and walk tall with the ribs stacked over the hips.",
        P((118, 66), (118, 118), (132, 78), (134, 190), eb=1, kb=0,
          face="right", toe=(146, 193), hand2=(142, 80), eb2=1,
          foot2=(100, 186), kb2=0, toe2=(112, 189)),
        P((118, 66), (118, 118), (132, 78), (104, 190), eb=1, kb=0,
          face="right", toe=(116, 193), hand2=(142, 80), eb2=1,
          foot2=(136, 186), kb2=0, toe2=(148, 189)),
    ),

    # --- core ------------------------------------------------------------- #
    "plank": plank_pose(
        "Forearms on the floor under the shoulders, body in one straight line from head to heels; hold.",
        shoulder=(74, 162), hip=(130, 166), hand=(98, 190), foot=(200, 176),
        toe=(208, 190),
        end_shoulder=(74, 163), end_hip=(130, 167),
    ),
    "bear_plank": plank_pose(
        "High plank with the knees bent and hovering off the floor, hips level, core braced; hold.",
        shoulder=(76, 140), hip=(130, 146), hand=(76, 190), foot=(188, 172),
        toe=(196, 190), eb=0, kb=1,
        end_shoulder=(76, 141), end_hip=(130, 147),
    ),
    "single_arm_plank": plank_pose(
        "High plank on one hand with feet wide and hips square; hold without rotating.",
        shoulder=(74, 142), hip=(128, 148), hand=(74, 190), foot=(192, 174),
        toe=(200, 190), eb=0, kb=0, hand2=(110, 152), eb2=1,
        end_shoulder=(74, 143), end_hip=(128, 149),
    ),
    "side_plank": V(
        "On one forearm and the side of the feet, lift the hips so the body forms a straight line; hold.",
        P((76, 164), (132, 172), (100, 190), (200, 188), eb=1, kb=0,
          face="right", toe=(209, 190), hand2=(124, 152), eb2=1,
          foot2=(200, 186), kb2=0),
        P((76, 165), (132, 173), (100, 190), (200, 188), eb=1, kb=0,
          face="right", toe=(209, 190), hand2=(124, 153), eb2=1,
          foot2=(200, 186), kb2=0),
    ),
    "side_plank_dip": V(
        "Hold a side plank, then dip the bottom hip toward the floor and lift back up.",
        P((76, 164), (132, 172), (100, 190), (200, 188), eb=1, kb=0,
          face="right", toe=(209, 190), hand2=(124, 152), eb2=1,
          foot2=(200, 186), kb2=0),
        P((76, 166), (130, 182), (100, 190), (200, 190), eb=1, kb=0,
          face="right", toe=(208, 192), hand2=(124, 170), eb2=1,
          foot2=(200, 188), kb2=0, toe2=(208, 190)),
    ),
    "copenhagen": V(
        "Side plank with the top leg resting on a bench; lift the hips and hold the body straight.",
        P((76, 164), (132, 172), (100, 190), (200, 188), eb=1, kb=0,
          face="right", toe=(209, 190), hand2=(124, 152), eb2=1,
          foot2=(198, 154), kb2=0, toe2=(208, 148),
          anchors={"bench": (154, 158, 232)}),
        P((76, 165), (132, 173), (100, 190), (200, 188), eb=1, kb=0,
          face="right", toe=(209, 190), hand2=(124, 153), eb2=1,
          foot2=(198, 154), kb2=0, toe2=(208, 148),
          anchors={"bench": (154, 158, 232)}),
    ),
    "hollow": V(
        "Lie on the back and press the lower back into the floor with arms overhead and legs low; hold.",
        P((90, 174), (134, 184), (50, 148), (200, 162), eb=0, kb=0,
          face="up", toe=(208, 150)),
        P((90, 175), (134, 185), (50, 149), (200, 163), eb=0, kb=0,
          face="up", toe=(208, 151)),
    ),
    "hollow_rock": V(
        "From a hollow body, rock backward and forward keeping the lower back rounded to the floor.",
        P((90, 174), (134, 184), (50, 148), (200, 162), eb=0, kb=0,
          face="up", toe=(208, 150)),
        P((94, 162), (134, 186), (52, 138), (196, 150), eb=0, kb=0,
          face="up", toe=(204, 138)),
    ),
    "leg_raise": V(
        "Lie flat with hands by the hips; lift the straight legs to vertical, then lower without arching the back.",
        P((88, 180), (134, 186), (134, 189), (206, 188), eb=0, kb=0,
          face="up", toe=(214, 176)),
        P((88, 180), (134, 186), (134, 189), (152, 116), eb=0, kb=0,
          face="up", toe=(158, 104)),
    ),
    "reverse_crunch": V(
        "Lie on the back with the knees bent; curl the pelvis toward the ribs to lift the hips, then lower slowly.",
        P((88, 180), (132, 186), (133, 189), (152, 146), eb=0, kb=-1,
          face="up", toe=(160, 138)),
        P((86, 182), (128, 168), (133, 191), (140, 118), eb=0, kb=-1,
          face="up", toe=(148, 110)),
    ),
    "crunch": V(
        "Knees bent and feet flat, hands by the temples; curl the shoulders off the floor toward the knees and lower slowly.",
        P((82, 172), (132, 184), (80, 156), (176, 186), eb=-1, kb=-1,
          face="up", toe=(188, 188), hand2=(90, 158), eb2=-1,
          foot2=(166, 186), kb2=-1, toe2=(178, 188)),
        P((98, 152), (132, 184), (96, 138), (176, 186), eb=-1, kb=-1,
          face="up", toe=(188, 188), hand2=(106, 140), eb2=-1,
          foot2=(166, 186), kb2=-1, toe2=(178, 188)),
    ),
    "bicycle": V(
        "Alternate drawing one knee toward the opposite elbow while extending the other leg, pedalling smoothly.",
        P((94, 160), (132, 184), (86, 148), (150, 150), eb=-1, kb=-1,
          face="up", toe=(158, 162), foot2=(200, 160), kb2=0,
          toe2=(208, 152), spine=(104, 172)),
        P((98, 152), (132, 184), (92, 140), (180, 158), eb=-1, kb=-1,
          face="up", toe=(188, 152), foot2=(156, 144), kb2=-1,
          toe2=(164, 156), spine=(110, 170)),
    ),
    "dead_bug": V(
        "Lie on the back with arms up and knees at 90 degrees; extend one leg and the opposite arm, then switch.",
        P((86, 176), (132, 184), (86, 130), (156, 148), eb=0, kb=-1,
          face="up", toe=(168, 148), hand2=(94, 130), eb2=0,
          foot2=(156, 146), kb2=-1, toe2=(168, 146)),
        P((86, 176), (132, 184), (86, 130), (192, 150), eb=0, kb=0,
          face="up", toe=(200, 142), hand2=(52, 144), eb2=0,
          foot2=(156, 146), kb2=-1, toe2=(168, 146)),
    ),
    "bird_dog": V(
        "On hands and knees, reach one arm forward and the opposite leg back, keeping the hips level, then switch.",
        P((84, 142), (132, 144), (84, 188), (170, 180), eb=0, kb=1,
          face="down", toe=(182, 182), hand2=(92, 188), eb2=0,
          foot2=(170, 180), kb2=1, toe2=(182, 182)),
        P((84, 142), (132, 144), (38, 126), (204, 142), eb=0, kb=0,
          face="down", toe=(214, 138), hand2=(92, 188), eb2=0,
          foot2=(170, 180), kb2=1, toe2=(182, 182)),
    ),
    "rollout": V(
        "Kneel with the wheel under the shoulders; roll forward as far as the lower back stays flat, then pull back with the abs.",
        P((96, 140), (142, 156), (96, 190), (200, 188), eb=0, kb=1,
          face="down", toe=(212, 186)),
        P((93, 169), (143, 182), (48, 188), (214, 190), eb=0, kb=1,
          face="down", toe=(226, 184)),
    ),
    "l_sit": V(
        "Support on straight arms on the bars with the legs lifted straight out in front; hold.",
        P((118, 102), (122, 152), (104, 148), (195, 150), eb=0, kb=0,
          face="right", toe=(203, 142), hand2=(132, 148), eb2=0,
          anchors={"dip_bars": (86, 150, 166)}),
        P((118, 103), (122, 153), (104, 148), (195, 150), eb=0, kb=0,
          face="right", toe=(203, 142), hand2=(132, 148), eb2=0,
          anchors={"dip_bars": (86, 150, 166)}),
    ),
    "tuck_l_sit": V(
        "Support on straight arms on the bars with the knees tucked tight to the chest; hold.",
        P((118, 102), (122, 152), (104, 148), (164, 122), eb=0, kb=-1,
          face="right", toe=(172, 132), hand2=(132, 148), eb2=0,
          anchors={"dip_bars": (86, 150, 166)}),
        P((118, 103), (122, 153), (104, 148), (164, 122), eb=0, kb=-1,
          face="right", toe=(172, 132), hand2=(132, 148), eb2=0,
          anchors={"dip_bars": (86, 150, 166)}),
    ),
    "v_sit": V(
        "Sit on the hips and lift the straight legs and torso into a V, reaching the hands toward the toes; hold.",
        P((86, 142), (128, 176), (128, 118), (176, 120), eb=0, kb=0,
          face="right", toe=(182, 108)),
        P((87, 143), (128, 177), (129, 119), (176, 121), eb=0, kb=0,
          face="right", toe=(182, 109)),
    ),
    "dragon_flag": V(
        "Grip the bench behind the head and lift the straight body off it; lower toward the floor under control.",
        P((76, 156), (128, 156), (58, 170), (202, 156), eb=1, kb=0,
          face="up", toe=(210, 148), anchors={"bench": (44, 160, 120)}),
        P((76, 158), (130, 174), (58, 172), (196, 191), eb=1, kb=0,
          face="up", toe=(206, 194), anchors={"bench": (44, 160, 120)}),
    ),
    "hanging_raise": V(
        "Hang from the bar and lift the straight legs to horizontal, then lower under control.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 63), (118, 115), (118, 14), (188, 99), eb=0, kb=0,
          face="right", toe=(196, 91), anchors={"bar": (46, 14, 196)}),
    ),
    "hanging_knee_raise": V(
        "Hang from the bar and draw both knees toward the chest, then lower slowly.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 63), (118, 115), (118, 14), (150, 99), eb=0, kb=-1,
          face="right", toe=(158, 107), anchors={"bar": (46, 14, 196)}),
    ),
    "toes_to_bar": V(
        "Hang from the bar and lift the straight legs until the toes reach the bar, then lower under control.",
        P((118, 63), (118, 115), (118, 14), (118, 188), eb=0, kb=0,
          face="right", toe=(127, 191), anchors={"bar": (46, 14, 196)}),
        P((118, 40), (118, 92), (118, 14), (124, 20), eb=1, kb=0,
          face="right", toe=(130, 14), anchors={"bar": (46, 14, 196)}),
    ),
    "rotation": V(
        "Seated and leaning back with the feet up, rotate the weight from one side of the body to the other.",
        P((92, 160), (130, 184), (104, 154), (170, 186), eb=1, kb=-1,
          face="right", toe=(182, 190)),
        P((92, 160), (130, 184), (138, 152), (170, 186), eb=1, kb=-1,
          face="right", toe=(182, 190)),
    ),
    "pallof": V(
        "Band anchored to the side at chest height; press the handle straight forward and resist the rotation.",
        P((118, 66), (118, 118), (132, 80), (118, 192), eb=1, kb=0,
          face="right", toe=(130, 195), hand2=(136, 82), eb2=1,
          anchors={"band": (40, 90)}),
        P((118, 66), (118, 118), (166, 76), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(166, 80), eb2=0,
          anchors={"band": (40, 90)}),
    ),
    "reverse_plank": V(
        "Face up with the hands under the shoulders and heels on the floor, hips lifted so the body is straight; hold.",
        P((86, 140), (138, 154), (86, 190), (204, 176), eb=0, kb=0,
          face="up", toe=(214, 162)),
        P((86, 141), (138, 155), (86, 190), (204, 176), eb=0, kb=0,
          face="up", toe=(214, 162)),
    ),
    "renegade": V(
        "From a high plank with weights on the floor, row one weight to the hip without rotating, then switch.",
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190), hand2=(90, 188), eb2=0),
        P((72, 142), (124, 148), (72, 190), (190, 174), eb=0, kb=0,
          face="down", toe=(198, 190), hand2=(112, 156), eb2=1),
    ),
    "cobra": V(
        "Lie face down with the hands under the shoulders; press the chest up while the hips stay heavy on the floor.",
        P((90, 178), (140, 184), (104, 188), (206, 190), eb=1, kb=0,
          face="down", toe=(218, 188), spine=(116, 180)),
        P((112, 140), (140, 184), (112, 189), (206, 190), eb=0, kb=0,
          face="down", toe=(218, 188), spine=(122, 162)),
    ),
    "back_bridge": V(
        "Lie on the back, plant the hands and feet and press the hips and chest up into an arch, then lower.",
        P((86, 182), (134, 184), (52, 188), (170, 188), eb=1, kb=-1,
          face="up", toe=(182, 190)),
        P((90, 156), (140, 130), (54, 190), (172, 188), eb=0, kb=-1,
          face="up", toe=(184, 190), spine=(110, 120)),
    ),
    "lever_row": V(
        "Hang in a horizontal front lever and pull the straight body toward the bar, then lower under control.",
        P((96, 76), (148, 84), (96, 26), (216, 80), eb=0, kb=0,
          face="up", toe=(224, 72), anchors={"bar": (38, 26, 200)}),
        P((96, 48), (148, 62), (96, 26), (216, 58), eb=-1, kb=0,
          face="up", toe=(224, 50), anchors={"bar": (38, 26, 200)}),
    ),
    "tuck_lever_row": V(
        "Hang in a tuck front lever and pull the body toward the bar, then lower under control.",
        P((96, 76), (148, 80), (96, 26), (178, 116), eb=0, kb=1,
          face="up", toe=(186, 108), anchors={"bar": (38, 26, 200)}),
        P((96, 52), (148, 58), (96, 26), (174, 100), eb=-1, kb=1,
          face="up", toe=(182, 92), anchors={"bar": (38, 26, 200)}),
    ),
    "woodchop": V(
        "Hold the weight at the hip and sweep it diagonally up and across to the opposite shoulder, then reverse.",
        P((118, 66), (118, 118), (130, 112), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(126, 114), eb2=0),
        P((118, 66), (118, 118), (86, 32), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(80, 38), eb2=0),
    ),

    # --- mobility --------------------------------------------------------- #
    "stretch": V(
        "Standing forward fold: hinge from the hips with soft knees and let the hands reach toward the floor.",
        P((106, 66), (128, 116), (116, 114), (124, 189), eb=0, kb=1,
          face="right", toe=(136, 192)),
        P((86, 148), (132, 116), (114, 188), (120, 188), eb=0, kb=1,
          face="right", toe=(132, 191), spine=(104, 130)),
    ),
    "hip_flexor_stretch": V(
        "Half-kneeling lunge with the rear knee down; tuck the pelvis and shift the hips gently forward.",
        P((116, 98), (120, 150), (130, 126), (160, 190), eb=1, kb=-1,
          face="right", toe=(172, 193), foot2=(66, 174), kb2=-1,
          toe2=(78, 188)),
        P((126, 98), (124, 152), (146, 128), (160, 190), eb=1, kb=-1,
          face="right", toe=(172, 193), foot2=(62, 174), kb2=-1,
          toe2=(74, 188)),
    ),
    "pigeon": V(
        "Front shin across the floor with the back leg extended; keep the hips square and fold forward over the front shin.",
        P((138, 118), (132, 168), (116, 160), eb=1,
          face="right", toe=(138, 192), foot=(128, 190), knee=(98, 184),
          hand2=(124, 162), eb2=1, foot2=(204, 182), knee2=(168, 180),
          toe2=(214, 176)),
        P((82, 174), (132, 168), (36, 182), eb=0,
          face="down", toe=(138, 192), foot=(128, 190), knee=(98, 184),
          hand2=(34, 180), eb2=0, foot2=(204, 182), knee2=(168, 180),
          toe2=(214, 176)),
    ),
    "calf_stretch": V(
        "Ball of the foot against the wall with the heel down and the leg straight; lean the hips forward over the toes.",
        P((146, 70), (130, 120), (172, 98), (152, 186), eb=1, kb=0,
          face="right", toe=(168, 170), foot2=(122, 190), kb2=0,
          toe2=(134, 193), anchors={"wall": 174}),
        P((150, 72), (134, 122), (172, 98), (152, 186), eb=1, kb=0,
          face="right", toe=(168, 170), foot2=(122, 192), kb2=0,
          toe2=(134, 195), anchors={"wall": 174}),
    ),
    "seated_forward_fold": V(
        "Sit with the legs straight ahead, hinge from the hips and reach toward the toes with a long spine.",
        P((118, 126), (118, 178), (124, 160), (191, 180), eb=1, kb=0,
          face="right", toe=(199, 170)),
        P((168, 160), (118, 178), (212, 178), (191, 180), eb=0, kb=0,
          face="down", toe=(199, 170), spine=(144, 172)),
    ),
    "couch_stretch": V(
        "Kneel with the back foot up against the wall and the knee near it; tuck the pelvis under and stay tall.",
        P((92, 112), (88, 164), (120, 152), (140, 190), eb=1, kb=-1,
          face="right", toe=(152, 193), foot2=(62, 154), kb2=-1,
          toe2=(58, 142), anchors={"wall": 56}),
        P((96, 114), (92, 166), (124, 154), (140, 190), eb=1, kb=-1,
          face="right", toe=(152, 193), foot2=(62, 154), kb2=-1,
          toe2=(58, 142), anchors={"wall": 56}),
    ),
    "downward_dog": V(
        "Hands and feet on the floor with the hips high, spine long and heels reaching down.",
        P((94, 146), (136, 116), (72, 190), (174, 178), eb=0, kb=0,
          face="down", toe=(182, 188), spine=(116, 124)),
        P((94, 147), (136, 117), (72, 190), (174, 178), eb=0, kb=0,
          face="down", toe=(182, 188), spine=(116, 125)),
    ),
    "puppy": V(
        "Kneel with the hips back and the arms reaching forward, chest lowering toward the floor.",
        P((84, 172), (130, 150), (38, 186), (166, 186), eb=0, kb=1,
          face="down", toe=(178, 184), spine=(106, 164)),
        P((86, 174), (132, 152), (40, 188), (168, 188), eb=0, kb=1,
          face="down", toe=(180, 186), spine=(108, 166)),
    ),
    "cat_cow": V(
        "On hands and knees, alternate rounding the spine up (cat) and dipping the belly with the tailbone lifted (cow).",
        P((88, 142), (134, 148), (84, 188), (170, 188), eb=0, kb=1,
          face="down", toe=(182, 186), spine=(108, 104)),
        P((92, 142), (138, 148), (84, 188), (174, 188), eb=0, kb=1,
          face="down", toe=(186, 186), spine=(110, 162)),
    ),
    "thoracic_rotation": V(
        "From hands and knees, thread one arm under the body, then rotate the chest open toward the ceiling.",
        P((88, 142), (132, 144), (84, 188), (170, 180), eb=0, kb=1,
          face="down", toe=(182, 182), hand2=(92, 188), eb2=0,
          foot2=(170, 180), kb2=1, toe2=(182, 182)),
        P((88, 144), (132, 146), (120, 112), (170, 180), eb=1, kb=1,
          face="up", toe=(182, 182), hand2=(92, 190), eb2=0,
          foot2=(170, 180), kb2=1, toe2=(182, 182), spine=(108, 124)),
    ),
    "wall_slide": V(
        "Back and arms against the wall in a goalpost position, slide the hands up overhead while keeping the ribs down.",
        P((118, 66), (118, 118), (156, 44), (118, 192), eb=1, kb=0,
          face="right", toe=(130, 195), anchors={"wall": 160}),
        P((118, 66), (118, 118), (150, 30), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), anchors={"wall": 160}),
    ),
    "dislocate": V(
        "Hold the band with straight wide hands; pass it overhead and behind the body without bending the elbows, then reverse.",
        P((118, 66), (118, 118), (166, 66), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(164, 70), eb2=0),
        P((118, 66), (118, 118), (86, 30), (118, 192), eb=0, kb=0,
          face="right", toe=(130, 195), hand2=(82, 34), eb2=0),
    ),
    "halo": V(
        "Circle the bell around the head, keeping the ribs down and the shoulders controlled.",
        P((118, 66), (118, 118), (138, 58), (118, 192), eb=1, kb=0,
          face="right", toe=(130, 195)),
        P((118, 66), (118, 118), (100, 58), (118, 192), eb=1, kb=0,
          face="right", toe=(130, 195)),
    ),
    "tibialis_raise": V(
        "Lean the back against the wall with the heels planted; pull the toes toward the shins until the body rocks back.",
        P((76, 70), (80, 122), (94, 114), (100, 188), eb=1, kb=0,
          face="right", toe=(112, 191), anchors={"wall": 62}),
        P((72, 68), (76, 120), (92, 112), (100, 188), eb=1, kb=0,
          face="right", toe=(106, 176), anchors={"wall": 62}),
    ),
    "ankle_rocks": V(
        "In a half-kneeling stance, rock the front knee forward over the toes while the heel stays down.",
        P((114, 98), (114, 148), (130, 126), (146, 190), eb=1, kb=-1,
          face="right", toe=(158, 193), foot2=(70, 176), kb2=-1,
          toe2=(82, 188)),
        P((124, 100), (126, 148), (144, 126), (146, 190), eb=1, kb=-1,
          face="right", toe=(158, 193), foot2=(70, 176), kb2=-1,
          toe2=(82, 188)),
    ),
    "wrist_prep": V(
        "On hands and knees, rock the shoulders forward and back over the hands to work through the wrists.",
        P((92, 142), (144, 150), (90, 190), (180, 186), eb=0, kb=1,
          face="down", toe=(192, 184), hand2=(96, 190), eb2=0,
          foot2=(180, 186), kb2=1, toe2=(192, 184)),
        P((100, 142), (148, 150), (90, 190), (184, 186), eb=0, kb=1,
          face="down", toe=(196, 184), hand2=(98, 190), eb2=0,
          foot2=(184, 186), kb2=1, toe2=(196, 184)),
    ),
    "jefferson": V(
        "Stand tall holding the weight; roll down vertebra by vertebra with a light load, then roll back up.",
        stand(hand=(128, 114), eb=0),
        P((86, 148), (132, 116), (114, 188), (120, 188), eb=0, kb=1,
          face="right", toe=(132, 191), spine=(104, 130)),
    ),
    "world_greatest": V(
        "Step into a deep lunge, plant the hands inside the front foot, then rotate one arm toward the ceiling.",
        P((154, 140), (106, 146), (148, 188), eb=0,
          face="down", toe=(176, 193), foot=(164, 190), kb=-1,
          hand2=(158, 188), eb2=0, foot2=(68, 176), kb2=-1, toe2=(58, 190)),
        P((152, 138), (106, 146), (148, 187), eb=0,
          face="right", toe=(176, 193), foot=(164, 190), kb=-1,
          hand2=(170, 92), eb2=0, foot2=(68, 176), kb2=-1, toe2=(58, 190)),
    ),
    "ninety_ninety": V(
        "Sit with one leg bent in front at 90 degrees and the other bent to the side, then switch sides.",
        P((126, 126), (124, 176), (142, 158), eb=1,
          face="right", toe=(172, 186), foot=(160, 188), knee=(156, 154),
          hand2=(140, 162), eb2=1, foot2=(64, 186), knee2=(88, 164),
          toe2=(54, 186)),
        P((126, 126), (124, 176), (142, 158), eb=1,
          face="right", toe=(54, 186), foot=(64, 186), knee=(88, 164),
          hand2=(140, 162), eb2=1, foot2=(160, 188), knee2=(156, 154),
          toe2=(172, 186)),
    ),
    "deep_squat_hold": V(
        "Sit into the deepest squat with the feet flat, chest tall and elbows pressing the knees out; hold and breathe.",
        P((122, 108), (128, 160), (148, 142), (136, 188), eb=1, kb=-1,
          face="right", toe=(148, 191)),
        P((122, 110), (128, 162), (148, 144), (136, 188), eb=1, kb=-1,
          face="right", toe=(148, 191)),
    ),

    # --- conditioning ----------------------------------------------------- #
    "jump": V(
        "Dip into a quarter squat, swing the arms and jump as high as possible, landing softly.",
        P((114, 102), (128, 150), (132, 138), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
        P((118, 52), (120, 96), (160, 30), (134, 160), eb=1, kb=1,
          face="right", toe=(146, 168)),
    ),
    "broad_jump": V(
        "Load into a squat, swing the arms and bound forward as far as possible, landing softly.",
        P((114, 102), (128, 150), (132, 138), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
        P((104, 66), (136, 100), (148, 44), (190, 146), eb=0, kb=0,
          face="right", toe=(200, 154), hand2=(58, 48), eb2=0),
    ),
    "tuck_jump": V(
        "Jump off both feet and tuck the knees toward the chest in the air, then extend to land.",
        P((114, 102), (128, 150), (132, 138), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
        P((118, 72), (118, 124), (146, 66), (150, 122), eb=1, kb=-1,
          face="right", toe=(160, 130)),
    ),
    "jacks": V(
        "Stand with feet together and arms by the sides; jump the feet wide while raising the arms overhead.",
        P((105, 66), (110, 118), (98, 112), (104, 190), eb=1, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(138, 112), eb2=1, foot2=(132, 190),
          kb2=0, toe2=(132, 193)),
        P((105, 64), (110, 120), (74, 26), (88, 190), eb=0, kb=0,
          view="front", face="front", toe=(84, 192), shoulder2=(131, 64),
          hip2=(126, 120), hand2=(162, 26), eb2=0, foot2=(148, 190),
          kb2=0, toe2=(152, 192)),
    ),
    "knees": V(
        "Run in place, driving one knee at a time to hip height with a quick, light rhythm.",
        P((118, 62), (118, 114), (136, 94), (118, 186), eb=1, kb=0,
          face="right", toe=(130, 189), foot2=(150, 140), kb2=-1,
          toe2=(150, 152)),
        P((118, 62), (118, 114), (136, 94), (150, 140), eb=1, kb=-1,
          face="right", toe=(150, 152), foot2=(118, 186), kb2=0,
          toe2=(130, 189)),
    ),
    "burpee": V(
        "Squat and place the hands down, jump back to plank, return and jump up with the arms overhead.",
        P((100, 140), (144, 164), (100, 188), (170, 190), eb=0, kb=-1,
          face="down", toe=(182, 193)),
        P((118, 52), (120, 96), (74, 32), (120, 162), eb=0, kb=1,
          face="right", toe=(132, 168), hand2=(164, 32), eb2=0),
    ),
    "mountain_climber": V(
        "From a high plank, drive one knee toward the chest at a time, keeping the hips low and steady.",
        P((74, 142), (124, 148), (74, 190), (188, 178), eb=0, kb=0,
          face="down", toe=(196, 190)),
        P((74, 142), (124, 148), (74, 190), (140, 172), eb=0, kb=-1,
          face="down", toe=(148, 182), foot2=(188, 178), kb2=0,
          toe2=(196, 190)),
    ),
    "crawl": V(
        "Bear crawl: hands and feet on the floor with knees off the ground, moving opposite limbs together.",
        P((84, 142), (136, 144), (84, 188), (180, 184), eb=0, kb=1,
          face="down", toe=(192, 188), hand2=(92, 188), eb2=0,
          foot2=(180, 184), kb2=1, toe2=(192, 188)),
        P((92, 144), (140, 148), (114, 188), (204, 184), eb=0, kb=0,
          face="down", toe=(214, 188), hand2=(92, 190), eb2=0,
          foot2=(180, 184), kb2=1, toe2=(192, 188)),
    ),
    "crab": V(
        "Reverse tabletop with hands and feet on the floor and hips lifted; step opposite limbs sideways.",
        P((86, 160), (130, 150), (50, 190), (168, 188), eb=0, kb=1,
          face="up", toe=(180, 186), hand2=(48, 189), eb2=0,
          foot2=(168, 188), kb2=1, toe2=(180, 186)),
        P((94, 156), (138, 146), (58, 190), (190, 188), eb=0, kb=1,
          face="up", toe=(202, 186), hand2=(58, 188), eb2=0,
          foot2=(190, 188), kb2=1, toe2=(202, 186)),
    ),
    "inchworm": V(
        "Fold forward with the hands on the floor, walk them out to a plank, then walk the feet back in.",
        P((86, 148), (132, 116), (115, 188), (120, 188), eb=0, kb=1,
          face="down", toe=(132, 191), spine=(104, 130)),
        P((74, 142), (124, 148), (74, 190), (188, 178), eb=0, kb=0,
          face="down", toe=(196, 190)),
    ),
    "punch": V(
        "From a fighting stance, drive one straight punch forward and return the hand to guard.",
        P((118, 66), (118, 118), (138, 60), (106, 190), eb=1, kb=0,
          face="right", toe=(118, 193), hand2=(134, 68), eb2=1,
          foot2=(140, 188), kb2=0, toe2=(152, 190)),
        P((118, 66), (118, 118), (166, 64), (106, 190), eb=0, kb=0,
          face="right", toe=(118, 193), hand2=(134, 68), eb2=1,
          foot2=(140, 188), kb2=0, toe2=(152, 190)),
    ),
    "rope": V(
        "Swing the rope from the wrists and bounce lightly off the balls of the feet.",
        P((118, 66), (118, 118), (130, 100), (118, 190), eb=1, kb=0,
          face="right", toe=(130, 193)),
        P((118, 64), (118, 116), (130, 96), (118, 174), eb=1, kb=1,
          face="right", toe=(130, 178)),
    ),
    "skater_jump": V(
        "Bound sideways from one leg to the other, swinging the free leg behind and landing softly.",
        P((114, 92), (126, 142), (138, 106), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195), foot2=(190, 140), kb2=-1,
          toe2=(198, 146)),
        P((110, 62), (112, 108), (140, 82), (150, 152), eb=1, kb=1,
          face="right", toe=(160, 164), foot2=(64, 160), kb2=1,
          toe2=(56, 166)),
    ),
    "squat_jump": V(
        "Squat down, then drive through both feet to jump, extending the hips fully in the air.",
        P((114, 102), (128, 150), (132, 138), (118, 192), eb=1, kb=-1,
          face="right", toe=(130, 195)),
        P((118, 52), (120, 96), (160, 30), (134, 160), eb=1, kb=1,
          face="right", toe=(146, 168)),
    ),

    # --- skill ------------------------------------------------------------ #
    "crow": V(
        "Crouch with the hands planted and the elbows slightly bent, rest the knees on the upper arms and lean forward until the feet lift.",
        P((84, 144), (128, 136), (88, 190), (132, 152), eb=1, kb=0,
          face="left", toe=(142, 146), elbow=(92, 168), knee=(96, 158),
          hand2=(100, 190), eb2=1, elbow2=(104, 170),
          foot2=(136, 154), knee2=(104, 162), toe2=(146, 148)),
        P((84, 146), (128, 138), (88, 190), (132, 154), eb=1, kb=0,
          face="left", toe=(142, 148), elbow=(92, 170), knee=(96, 160),
          hand2=(100, 190), eb2=1, elbow2=(104, 172),
          foot2=(136, 156), knee2=(104, 164), toe2=(146, 150)),
    ),
    "headstand": V(
        "Place the head and hands on the floor in a triangle; lift the legs until the body is stacked upside down.",
        P((118, 174), (118, 122), (98, 190), (118, 48), eb=1, kb=0,
          face="down", toe=(110, 42), hand2=(138, 190), eb2=1),
        P((118, 175), (118, 123), (98, 190), (118, 49), eb=1, kb=0,
          face="down", toe=(110, 43), hand2=(138, 190), eb2=1),
    ),
    "skill_lever": V(
        "Hang from the bar and lift the straight body until it is horizontal, squeezing the glutes and bracing the core.",
        P((96, 76), (148, 76), (96, 26), (216, 76), eb=0, kb=0,
          face="up", toe=(224, 68), anchors={"bar": (38, 26, 200)}),
        P((96, 76), (148, 76), (96, 26), (216, 76), eb=0, kb=0,
          face="up", toe=(224, 68), anchors={"bar": (38, 26, 200)}),
    ),
    "tuck_lever": V(
        "Hang from the bar and lift the body horizontal with the knees tucked tightly to the chest.",
        P((96, 76), (148, 76), (96, 26), (178, 112), eb=0, kb=1,
          face="up", toe=(186, 104), anchors={"bar": (38, 26, 200)}),
        P((96, 76), (148, 76), (96, 26), (178, 112), eb=0, kb=1,
          face="up", toe=(186, 104), anchors={"bar": (38, 26, 200)}),
    ),
    "skill_planche": V(
        "Hands on the floor below the hips, arms straight and body horizontal; lean the shoulders forward and hold.",
        P((86, 140), (142, 138), (86, 189), (214, 132), eb=0, kb=0,
          face="down", toe=(222, 124)),
        P((88, 144), (144, 140), (86, 189), (214, 134), eb=0, kb=0,
          face="down", toe=(222, 126)),
    ),
    "tuck_planche": V(
        "Hands on the floor below the hips, arms straight; tuck the knees to the chest and hold the body horizontal.",
        P((86, 140), (138, 140), (86, 190), (160, 156), eb=0, kb=1,
          face="down", toe=(168, 166)),
        P((88, 143), (140, 142), (86, 190), (160, 158), eb=0, kb=1,
          face="down", toe=(168, 168)),
    ),
    "planche_lean": V(
        "Hands on the floor below the hips, arms straight; lean the shoulders forward over the hands with the feet on the floor.",
        P((90, 142), (140, 158), (90, 190), (206, 176), eb=0, kb=0,
          face="down", toe=(214, 188)),
        P((92, 144), (142, 162), (90, 190), (208, 176), eb=0, kb=0,
          face="down", toe=(216, 186)),
    ),
    "flag": V(
        "Grip the pole and lift the straight body horizontal to the side, bracing the core and pushing with the bottom arm.",
        P((86, 120), (140, 120), (56, 96), (214, 120), eb=1, kb=0,
          face="up", toe=(222, 112), hand2=(56, 146), eb2=1,
          anchors={"pole": (56, 66, 188)}),
        P((88, 121), (142, 121), (56, 96), (216, 121), eb=1, kb=0,
          face="up", toe=(224, 113), hand2=(56, 146), eb2=1,
          anchors={"pole": (56, 66, 188)}),
    ),
    "support": V(
        "Support the body on straight arms with the shoulders pressed down and the legs together; hold.",
        P((118, 72), (120, 122), (108, 120), (140, 186), eb=0, kb=1,
          face="right", toe=(152, 190), hand2=(128, 120), eb2=0,
          anchors={"dip_bars": (78, 120, 158)}),
        P((118, 73), (120, 123), (108, 120), (140, 187), eb=0, kb=1,
          face="right", toe=(152, 191), hand2=(128, 120), eb2=0,
          anchors={"dip_bars": (78, 120, 158)}),
    ),
    "ring_support": V(
        "Support the body on the rings with straight arms, rings turned out and legs together; hold.",
        P((118, 72), (120, 122), (108, 120), (140, 186), eb=0, kb=1,
          face="right", toe=(152, 190), hand2=(128, 120), eb2=0),
        P((118, 73), (120, 123), (108, 120), (140, 187), eb=0, kb=1,
          face="right", toe=(152, 191), hand2=(128, 120), eb2=0),
    ),
    "get_up": V(
        "From lying on the back with one arm straight up, roll to the elbow, post the hand and rise to standing with the bell overhead.",
        P((86, 180), (138, 184), (86, 132), (170, 184), eb=0, kb=-1,
          face="up", toe=(182, 188), anchors={}),
        stand(hand=(130, 18), eb=0),
    ),

    # --- accessory -------------------------------------------------------- #
    "curl": V(
        "Stand on the band with arms straight; curl the hands to the shoulders keeping the elbows pinned to the sides.",
        stand(hand=(128, 114), eb=0, anchors={"band": (118, 190)}),
        stand(hand=(132, 74), eb=1, anchors={"band": (118, 190)}),
    ),
    "triceps_extension": V(
        "Hands overhead with elbows bent; straighten the arms to extend the weight overhead, then lower behind the head.",
        stand(hand=(130, 48), eb=-1, anchors={"band": (118, 190)}),
        stand(hand=(132, 18), eb=0, anchors={"band": (118, 190)}),
    ),
    "lateral_raise": V(
        "Stand tall with the band or weights at the sides; raise the arms out to shoulder height and lower under control.",
        P((105, 66), (110, 118), (96, 110), (104, 190), eb=1, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(140, 110), eb2=1, foot2=(132, 190),
          kb2=0, toe2=(132, 193), anchors={"band": (118, 190)}),
        P((105, 66), (110, 118), (61, 66), (104, 190), eb=1, kb=0,
          view="front", face="front", toe=(104, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(175, 66), eb2=1, foot2=(132, 190),
          kb2=0, toe2=(132, 193), anchors={"band": (118, 190)}),
    ),
    "front_raise": V(
        "Stand tall with the weights in front of the thighs; raise the straight arms to shoulder height and lower slowly.",
        stand(hand=(136, 108), eb=0, anchors={"band": (118, 190)}),
        stand(hand=(166, 68), eb=0, anchors={"band": (118, 190)}),
    ),
    "fly": V(
        "Hinged forward with a flat back; open the straight arms out to the sides, squeeze the upper back, and lower.",
        P((86, 98), (132, 116), (88, 147), (124, 184), eb=0, kb=1,
          face="right", toe=(134, 190)),
        P((86, 98), (132, 116), (44, 74), (124, 184), eb=0, kb=1,
          face="right", toe=(134, 190), hand2=(128, 74), eb2=0),
    ),
    "shrug": V(
        "Stand tall with weights at the sides; lift the shoulders toward the ears and lower them slowly.",
        stand(hand=(128, 114), eb=0),
        P((118, 62), (118, 118), (127, 108), (118, 190), eb=0, kb=0,
          face="right", toe=(130, 193)),
    ),
    "calf_raise": V(
        "Stand tall and rise onto the balls of the feet as high as possible, then lower the heels under control.",
        stand(hand=(128, 114), foot=(118, 190), toe=(130, 194), eb=0),
        P((118, 52), (118, 104), (128, 100), (118, 176), eb=0, kb=0,
          face="right", toe=(130, 194)),
    ),
    "calf_deficit": V(
        "Stand with the toes on a step and the heels hanging off the edge; rise onto the toes and lower for a full stretch.",
        P((114, 60), (114, 112), (124, 108), (112, 180), eb=0, kb=0,
          face="right", toe=(126, 180), anchors={"box": (84, 180, 156)}),
        P((114, 48), (114, 98), (124, 96), (114, 170), eb=0, kb=0,
          face="right", toe=(126, 180), anchors={"box": (84, 180, 156)}),
    ),
    "abduction": V(
        "Stand tall with a slight knee bend and the band above the knees or ankles; push one knee out and apart against it.",
        P((105, 66), (110, 118), (106, 110), (100, 190), eb=1, kb=1,
          view="front", face="front", toe=(100, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(130, 110), eb2=1, foot2=(136, 190),
          kb2=-1, toe2=(136, 193),
          anchors={"band_loop": ((98, 152), (138, 152))}),
        P((105, 66), (110, 118), (106, 110), (100, 190), eb=1, kb=1,
          view="front", face="front", toe=(100, 193), shoulder2=(131, 66),
          hip2=(126, 118), hand2=(130, 110), eb2=1, foot2=(172, 172),
          kb2=-1, toe2=(180, 178),
          anchors={"band_loop": ((98, 152), (156, 142))}),
    ),
    "lateral_walk": V(
        "Take a quarter squat with the band above the knees and step sideways, keeping tension on the band and the chest upright.",
        P((105, 74), (110, 132), (112, 100), (98, 190), eb=1, kb=1,
          view="front", face="front", toe=(98, 193), shoulder2=(131, 74),
          hip2=(126, 132), hand2=(124, 100), eb2=1, foot2=(138, 190),
          kb2=-1, toe2=(138, 193),
          anchors={"band_loop": ((82, 158), (154, 158))}),
        P((109, 74), (114, 132), (116, 100), (98, 190), eb=1, kb=1,
          view="front", face="front", toe=(98, 193), shoulder2=(135, 74),
          hip2=(130, 132), hand2=(128, 100), eb2=1, foot2=(174, 188),
          kb2=-1, toe2=(184, 190),
          anchors={"band_loop": ((85, 157), (161, 155))}),
    ),
    "clamshell": V(
        "Lie on one side with the band above the knees; open the top knee against the band without rolling the hips back.",
        P((86, 166), (134, 174), (96, 188), eb=1,
          face="right", elbow=(72, 188), foot=(198, 184), knee=(170, 166),
          toe=(208, 188), foot2=(200, 186), knee2=(174, 170), toe2=(210, 190),
          hand2=(130, 160), eb2=1,
          anchors={"band_loop": ((166, 166), (178, 170))}),
        P((86, 166), (134, 174), (96, 188), eb=1,
          face="right", elbow=(72, 188), foot=(190, 168), knee=(160, 146),
          toe=(200, 162), foot2=(200, 186), knee2=(174, 170), toe2=(210, 190),
          hand2=(130, 160), eb2=1,
          anchors={"band_loop": ((154, 146), (172, 168))}),
    ),
}


# --------------------------------------------------------------------------- #
# pattern -> default variant

DEFAULT_VARIANT = {
    "horizontal_push": "floor",
    "vertical_push": "press",
    "horizontal_pull": "bent_over",
    "vertical_pull": "pull_up",
    "squat": "bodyweight",
    "hinge": "rdl",
    "lunge": "split_lunge",
    "carry": "farmers",
    "core": "plank",
    "mobility": "stretch",
    "conditioning": "jump",
    "skill": "handstand_h",
    "accessory": "curl",
}

RENDERERS = DEFAULT_VARIANT
WARNINGS = []


def last_warnings():
    return list(WARNINGS)


def pose_pair(pattern, variant):
    variant = variant or DEFAULT_VARIANT.get(pattern, "bodyweight")
    if variant not in POSES:
        WARNINGS.append("fallback: unknown variant %r, using default for %r" % (variant, pattern))
        variant = DEFAULT_VARIANT.get(pattern, "bodyweight")
    return POSES[variant]


ANCHOR_PROPS = ("bar", "pole", "bench", "box", "wall", "dip_bars")


def resolve_specs(catalogue, overrides):
    WARNINGS.clear()
    specs = {}
    for exercise in catalogue:
        override = overrides.get(exercise["id"]) or {}
        variant = override.get("variant") or DEFAULT_VARIANT.get(exercise["pattern"])
        props = override.get("props")
        if props is None:
            props = props_for(exercise)
        if variant in POSES:
            anchors = {}
            for frame in POSES[variant]:
                anchors.update(frame.get("anchors", {}))
            props = [p for p in props if p not in ANCHOR_PROPS or p in anchors]
        specs[exercise["id"]] = {"variant": variant, "props": props}
    return specs


def props_for(exercise):
    equipment = exercise.get("equipment") or []
    props = []
    if "pull_up_bar" in equipment:
        props.append("bar")
    if "rings" in equipment:
        props.append("rings")
    if "dip_bars" in equipment:
        props.append("dip_bars")
    if "bench" in equipment:
        props.append("bench")
    if "wall" in equipment:
        props.append("wall")
    if "chair" in equipment or "step" in equipment:
        props.append("box")
    if "dumbbell" in equipment:
        props.append("dumbbell")
    if "kettlebell" in equipment:
        props.append("kettlebell")
    if "resistance_band" in equipment:
        props.append("band")
    if "mat" in equipment:
        props.append("mat")
    if "ab_wheel" in equipment:
        props.append("wheel")
    if "jump_rope" in equipment:
        props.append("rope")
    return props


# --------------------------------------------------------------------------- #
# SVG


def _line(a, b, stroke, width=5, opacity=1.0, extra=""):
    return ('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
            'stroke-width="%s" stroke-linecap="round" opacity="%s"%s/>'
            % (a[0], a[1], b[0], b[1], stroke, width, opacity, extra))


def _circle(c, r, fill, stroke=None, width=2):
    stroke_attr = (' stroke="%s" stroke-width="%s"' % (stroke, width)) if stroke else ""
    return '<circle cx="%.1f" cy="%.1f" r="%s" fill="%s"%s/>' % (c[0], c[1], r, fill, stroke_attr)


def _behind(frame):
    fx, fy = frame["face_vec"]
    if fx == 0 and fy == 0:
        return (-4.0, -3.0)
    return (-fx * 4.5, -abs(fy) * 4.5)


def _torso_points(frame):
    sh = frame["torso_shoulder"]
    hp = frame["torso_hip"]
    ctrl = frame.get("spine")
    sw, hw = 8.0, 6.5
    side_a, side_b = [], []
    steps = 8
    for index in range(steps + 1):
        t = index / steps
        if ctrl:
            x = (1 - t) ** 2 * hp[0] + 2 * (1 - t) * t * ctrl[0] + t ** 2 * sh[0]
            y = (1 - t) ** 2 * hp[1] + 2 * (1 - t) * t * ctrl[1] + t ** 2 * sh[1]
            tx = 2 * (1 - t) * (ctrl[0] - hp[0]) + 2 * t * (sh[0] - ctrl[0])
            ty = 2 * (1 - t) * (ctrl[1] - hp[1]) + 2 * t * (sh[1] - ctrl[1])
        else:
            x = hp[0] + (sh[0] - hp[0]) * t
            y = hp[1] + (sh[1] - hp[1]) * t
            tx, ty = sh[0] - hp[0], sh[1] - hp[1]
        length = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / length, tx / length
        w = hw + (sw - hw) * t
        side_a.append((x + nx * w, y + ny * w))
        side_b.append((x - nx * w, y - ny * w))
    return side_a + side_b[::-1]


def _outlined(a, b, stroke, width):
    return (_line(a, b, "#ffffff", width + 3.2) + "\n"
            + _line(a, b, stroke, width, 1.0))


def _front_torso_points(frame):
    ts = frame["torso_shoulder"]
    th = frame["torso_hip"]
    dx, dy = ts[0] - th[0], ts[1] - th[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    bx, by = (th[0] - ts[0]) / length, (th[1] - ts[1]) / length
    wx = th[0] + dx * 0.58
    wy = th[1] + dy * 0.58
    sw, ww, hw = 17.0, 11.0, 13.0
    top_l = (ts[0] + nx * sw, ts[1] + ny * sw)
    top_r = (ts[0] - nx * sw, ts[1] - ny * sw)
    waist_r = (wx - nx * ww, wy - ny * ww)
    waist_l = (wx + nx * ww, wy + ny * ww)
    hip_r = (th[0] - nx * hw, th[1] - ny * hw)
    hip_l = (th[0] + nx * hw, th[1] + ny * hw)
    crotch = (th[0] + bx * 9.0, th[1] + by * 9.0)
    return [top_l, top_r, waist_r, hip_r, crotch, hip_l, waist_l]


def _draw_front_figure(frame):
    out = []
    arms = frame["arms"]
    legs = frame["legs"]
    hr = frame["head_r"]
    hc = frame["head"]

    points = _front_torso_points(frame)
    out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="1.8" '
               'stroke-linejoin="round"/>'
               % (" ".join("%.1f,%.1f" % p for p in points),
                  FRONT_TORSO, FRONT_STROKE))
    out.append(_line(frame["torso_shoulder"], frame["neck"], FRONT_STROKE, 7))
    out.append(_circle(hc, hr, "#ffffff", FRONT_STROKE, 2.2))
    out.append(_line((hc[0] - hr, hc[1] + 1.0),
                     (hc[0] - hr - 3.5, hc[1] + 1.0), FRONT_STROKE, 2.2))
    out.append(_line((hc[0] + hr, hc[1] + 1.0),
                     (hc[0] + hr + 3.5, hc[1] + 1.0), FRONT_STROKE, 2.2))

    out.append('<g class="limb right">')
    if len(legs) > 1:
        knee, foot = legs[1]
        hp = frame["hip2"]
        toe = frame.get("toe2", (foot[0] + 3.0, foot[1] + 4.0))
        out.append(_outlined(hp, knee, FRONT_RIGHT, 7.0))
        out.append(_outlined(knee, foot, FRONT_RIGHT, 6.0))
        out.append(_outlined(foot, toe, FRONT_RIGHT, 5.0))
    if len(arms) > 1:
        elbow, hand = arms[1]
        sh = frame["shoulder2"]
        out.append(_outlined(sh, elbow, FRONT_RIGHT, 5.5))
        out.append(_outlined(elbow, hand, FRONT_RIGHT, 5.0))
        out.append(_circle(hand, 2.6, FRONT_RIGHT))
    out.append("</g>")

    out.append('<g class="limb left">')
    knee, foot = legs[0]
    out.append(_outlined(frame["hip"], knee, FRONT_LEFT, 7.0))
    out.append(_outlined(knee, foot, FRONT_LEFT, 6.0))
    out.append(_outlined(foot, frame["toe"], FRONT_LEFT, 5.0))
    elbow, hand = arms[0]
    out.append(_outlined(frame["shoulder"], elbow, FRONT_LEFT, 5.5))
    out.append(_outlined(elbow, hand, FRONT_LEFT, 5.0))
    out.append(_circle(hand, 2.6, FRONT_LEFT))
    out.append("</g>")
    return out


def draw_figure(frame):
    if frame["view"] == "front":
        return _draw_front_figure(frame)
    out = []
    behind = _behind(frame)
    arms = frame["arms"]
    legs = frame["legs"]

    out.append('<g class="limb far">')
    if len(arms) > 1:
        elbow2, hand2 = arms[1]
        sh2 = frame["shoulder2"]
        out.append(_line(sh2, elbow2, FAR, 5.5))
        out.append(_line(elbow2, hand2, FAR, 5.0))
        out.append(_circle(hand2, 2.4, FAR))
    else:
        elbow, hand = arms[0]
        el2 = (elbow[0] + behind[0], elbow[1] + behind[1])
        hd2 = (hand[0] + behind[0], hand[1] + behind[1])
        out.append(_line(frame["shoulder"], el2, FAR, 5.5))
        out.append(_line(el2, hd2, FAR, 5.0))
    if len(legs) > 1:
        knee2, foot2 = legs[1]
        hp2 = frame["hip2"]
        toe2 = frame.get("toe2", (foot2[0] + 6, foot2[1] + 2))
        out.append(_line(hp2, knee2, FAR, 6.0))
        out.append(_line(knee2, foot2, FAR, 5.5))
        out.append(_line(foot2, toe2, FAR, 4.5))
    else:
        knee, foot = legs[0]
        kn2 = (knee[0] + behind[0], knee[1] + behind[1])
        ft2 = (foot[0] + behind[0], foot[1] + behind[1])
        toe2 = (frame["toe"][0] + behind[0], frame["toe"][1] + behind[1])
        out.append(_line(frame["hip"], kn2, FAR, 6.0))
        out.append(_line(kn2, ft2, FAR, 5.5))
        out.append(_line(ft2, toe2, FAR, 4.5))
    out.append("</g>")

    points = _torso_points(frame)
    out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="1.5" '
               'stroke-linejoin="round"/>'
               % (" ".join("%.1f,%.1f" % p for p in points), BODY, BODY))
    out.append(_line(frame["torso_shoulder"], frame["neck"], INK, 7))
    hr = frame["head_r"]
    out.append(_circle(frame["head"], hr, "#ffffff", INK, 2.2))
    fx, fy = frame["face_vec"]
    if fx or fy:
        out.append(_line(
            (frame["head"][0] + fx * hr * 0.9, frame["head"][1] + fy * hr * 0.9),
            (frame["head"][0] + fx * (hr + 3.5), frame["head"][1] + fy * (hr + 3.5)),
            INK, 2.2))

    out.append('<g class="limb near">')
    knee, foot = legs[0]
    out.append(_outlined(frame["hip"], knee, INK, 7.0))
    out.append(_outlined(knee, foot, INK, 6.0))
    out.append(_outlined(foot, frame["toe"], INK, 5.0))
    elbow, hand = arms[0]
    out.append(_outlined(frame["shoulder"], elbow, INK, 5.5))
    out.append(_outlined(elbow, hand, INK, 5.0))
    out.append(_circle(hand, 2.6, INK))
    out.append("</g>")
    return out


def _hands(frame):
    hands = [frame["hand"]]
    if len(frame["arms"]) > 1:
        hands.append(frame["arms"][1][1])
    return hands


def draw_props(props, frame, front=False, start=None, end=None):
    out = []
    anchors = frame.get("anchors", {})
    wanted = FRONT_PROPS if front else BACK_PROPS
    for prop in props:
        if prop not in wanted:
            continue
        out.append('<g class="prop prop-%s">' % prop)
        if prop == "bar":
            x1, y, x2 = anchors.get("bar") or (52, frame["hand"][1] - 4, 188)
            out.append(_line((x1, y), (x2, y), PROP, 5))
            top = max(y - 14, 6)
            out.append(_line((x1, y), (x1, top), PROP, 3))
            out.append(_line((x2, y), (x2, top), PROP, 3))
        elif prop == "pole":
            anchor = anchors.get("pole")
            if isinstance(anchor, (tuple, list)):
                x, y1, y2 = anchor
            else:
                x, y1, y2 = anchor or frame["hand"][0], 60, GROUND
            out.append(_line((x, y1), (x, y2), PROP, 5))
        elif prop == "rings":
            hands = _hands(frame)
            top = 20
            xs = [h[0] for h in hands]
            if len(xs) == 1:
                xs = [xs[0] - 10, xs[0] + 10]
            x1, x2 = min(xs), max(xs)
            if "rings" in anchors:
                x1, top, x2 = anchors["rings"]
            out.append(_line((x1 - 12, top), (x2 + 12, top), PROP, 3))
            for h in hands:
                out.append(_line((h[0], top), (h[0], h[1]), PROP, 2))
                out.append(_circle(h, 6, "none", PROP, 2.5))
        elif prop == "dip_bars":
            x1, y, x2 = anchors.get("dip_bars") or (
                frame["hand"][0] - 24, frame["hand"][1], frame["hand"][0] + 24)
            out.append(_line((x1, y), (x2, y), PROP, 5))
            out.append(_line((x1 + 4, y), (x1 + 4, GROUND), PROP, 3))
            out.append(_line((x2 - 4, y), (x2 - 4, GROUND), PROP, 3))
        elif prop == "bench":
            anchor = anchors.get("bench")
            if anchor:
                x1, y, x2 = anchor
            else:
                xs = [frame["shoulder"][0], frame["hip"][0]]
                x1, x2 = min(xs) - 20, max(xs) + 20
                y = max(frame["shoulder"][1], frame["hip"][1]) + 6
            out.append(_line((x1, y), (x2, y), PROP, 7))
            out.append(_line((x1 + 10, y), (x1 + 10, GROUND), PROP, 3))
            out.append(_line((x2 - 10, y), (x2 - 10, GROUND), PROP, 3))
        elif prop == "box":
            anchor = anchors.get("box")
            if anchor:
                x1, y, x2 = anchor
            else:
                x1, y, x2 = 96, min(frame["foot"][1], GROUND - 4), 180
            height = max(2.0, GROUND - y)
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2" '
                       'fill="#eef2f6" stroke="%s" stroke-width="2.5"/>'
                       % (x1, y, max(2.0, x2 - x1), height, PROP))
        elif prop == "wall":
            x = anchors.get("wall")
            if isinstance(x, (tuple, list)):
                x = x[0]
            if x is None:
                x = frame["hand"][0] - 6
            out.append(_line((x, 6), (x, GROUND), PROP, 5))
            for y in range(30, int(GROUND), 36):
                out.append(_line((x + 3, y), (x + 13, y + 9), PROP, 2))
        elif prop == "mat":
            out.append('<rect x="30" y="%.1f" width="180" height="6" rx="3" '
                       'fill="#cbd2d9"/>' % (GROUND - 3))
        elif prop == "band":
            if "band_loop" in anchors:
                a, b = anchors["band_loop"]
                out.append(_line(a, b, ACCENT, 2.5))
            elif "band" in anchors:
                anchor = anchors["band"]
                for hand in _hands(frame):
                    out.append(_line(anchor, hand, ACCENT, 2.2))
            else:
                hands = _hands(frame)
                if len(hands) > 1:
                    out.append(_line(hands[0], hands[1], ACCENT, 2.2))
        elif prop == "dumbbell":
            seen = set()
            for index, hand in enumerate(_hands(frame)):
                key = (round(hand[0], 1), round(hand[1], 1))
                if key in seen:
                    continue
                seen.add(key)
                elbow = frame["arms"][index][0] if index < len(frame["arms"]) else hand
                dx, dy = hand[0] - elbow[0], hand[1] - elbow[1]
                length = math.hypot(dx, dy) or 1.0
                px, py = -dy / length * 8, dx / length * 8
                a = (hand[0] - px, hand[1] - py)
                b = (hand[0] + px, hand[1] + py)
                out.append(_line(a, b, ACCENT, 4))
                out.append(_circle(a, 3.2, ACCENT))
                out.append(_circle(b, 3.2, ACCENT))
        elif prop == "kettlebell":
            for hand in _hands(frame):
                out.append(_line(hand, (hand[0], hand[1] + 5), ACCENT, 3))
                out.append(_circle((hand[0], hand[1] + 12), 7, "#fde8d7", ACCENT, 2.5))
        elif prop == "wheel":
            for hand in _hands(frame)[:1]:
                out.append(_circle(hand, 9, "none", ACCENT, 3))
                out.append(_circle(hand, 2.2, ACCENT))
        elif prop == "rope":
            hands = _hands(frame)
            for hand in hands:
                out.append(_line((hand[0] - 5, hand[1]), (hand[0] + 5, hand[1]), ACCENT, 4))
            if len(hands) > 1:
                h1, h2 = hands
                mid = (h1[0] + h2[0]) / 2
                out.append('<path d="M %.1f %.1f Q %.1f %.1f %.1f %.1f" fill="none" '
                           'stroke="%s" stroke-width="2" stroke-linecap="round"/>'
                           % (h1[0], h1[1], mid, GROUND + 4, h2[0], h2[1], ACCENT))
            else:
                h = hands[0]
                out.append('<path d="M %.1f %.1f C %.1f %.1f %.1f %.1f %.1f %.1f" '
                           'fill="none" stroke="%s" stroke-width="2" stroke-linecap="round"/>'
                           % (h[0], h[1], h[0] - 34, GROUND + 4, h[0] + 34, GROUND + 4,
                              h[0], h[1], ACCENT))
        elif prop == "barbell":
            hands = _hands(frame)
            xs = [h[0] for h in hands]
            y = min(h[1] for h in hands)
            out.append(_line((min(xs) - 26, y), (max(xs) + 26, y), ACCENT, 4))
        out.append("</g>")
    return out


def _arrow_svg(start, end):
    explicit = end.get("arrow")
    if explicit is False:
        return []
    if (isinstance(explicit, (tuple, list)) and len(explicit) == 2
            and isinstance(explicit[0], (tuple, list))):
        a, b = explicit
    else:
        joints = ("hip", "shoulder", "hand", "foot", "head", "knee", "elbow")
        best_joint, best_dist = None, 0.0
        for joint in joints:
            dist = math.hypot(end[joint][0] - start[joint][0],
                              end[joint][1] - start[joint][1])
            if dist > best_dist:
                best_joint, best_dist = joint, dist
        if best_joint is None or best_dist < 10:
            return []
        p = end[best_joint]
        dx = end[best_joint][0] - start[best_joint][0]
        dy = end[best_joint][1] - start[best_joint][1]
        ux, uy = dx / best_dist, dy / best_dist
        px, py = -uy, ux
        chosen = None
        for sign in (1, -1):
            off = 16.0 * sign
            a = (p[0] - ux * 18 + px * off, p[1] - uy * 18 + py * off)
            b = (p[0] + ux * 14 + px * off, p[1] + uy * 14 + py * off)
            if all(12 <= q[0] <= FRAME_W - 12 and 22 <= q[1] <= FRAME_H - 28
                   for q in (a, b)):
                chosen = (a, b)
                break
        if chosen is None:
            a = (max(12.0, min(FRAME_W - 12, p[0] - ux * 16)),
                 max(22.0, min(FRAME_H - 28, p[1] - uy * 16)))
            b = (max(12.0, min(FRAME_W - 12, p[0] + ux * 12)),
                 max(22.0, min(FRAME_H - 28, p[1] + uy * 12)))
            chosen = (a, b)
        a, b = chosen
    return ['<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
            'stroke-width="2.5" stroke-linecap="round" marker-end="url(#arrowhead)" '
            'class="motion-arrow"/>' % (a[0], a[1], b[0], b[1], ACCENT)]


def render_svg(exercise, show_labels=True):
    pattern = exercise.get("pattern")
    start, end = pose_pair(pattern, exercise.get("_variant"))
    props = exercise.get("_props")
    if props is None:
        props = props_for(exercise)
    desc = exercise.get("_desc") or end.get("desc") or ""
    name = exercise.get("name", "")

    width = FRAME_W * 2 + 12
    height = FRAME_H
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
             'viewBox="0 0 %d %d" role="img" aria-label="%s">'
             % (width, height, width, height, escape(name, {"\"": "&quot;"}))]
    parts.append('<title>%s</title>' % escape(name))
    parts.append('<desc>%s</desc>' % escape(desc))
    parts.append('<defs><marker id="arrowhead" viewBox="0 0 10 10" refX="8" '
                 'refY="5" markerWidth="6" markerHeight="6" '
                 'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" '
                 'fill="%s"/></marker></defs>' % ACCENT)
    parts.append('<rect width="%d" height="%d" fill="#ffffff"/>' % (width, height))

    for index, (frame, label) in enumerate(((start, "start"), (end, "end"))):
        offset = 6 + index * (FRAME_W + 6)
        parts.append('<g transform="translate(%d,0)">' % offset)
        parts.append(_line((16, GROUND), (FRAME_W - 8, GROUND), GROUND_INK, 2))
        parts.extend(draw_props(props, frame, front=False, start=start, end=end))
        parts.extend(draw_figure(frame))
        parts.extend(draw_props(props, frame, front=True, start=start, end=end))
        if label == "end":
            parts.extend(_arrow_svg(start, end))
        parts.append(f'<text x="{FRAME_W // 2}" y="{FRAME_H - 8}" '
                     f'font-family="Helvetica, Arial, sans-serif" font-size="10" '
                     f'fill="{INK_SOFT}" text-anchor="middle">{label}</text>')
        parts.append("</g>")

    if show_labels:
        parts.append(f'<text x="{width // 2}" y="16" '
                     f'font-family="Helvetica, Arial, sans-serif" font-size="12" '
                     f'fill="{INK}" text-anchor="middle">{escape(name)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# CLI


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def missing_diagrams(catalogue_path, out_dir):
    return [e["id"] for e in load_json(catalogue_path)
            if not os.path.exists(os.path.join(out_dir, e["id"] + ".svg"))]


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser = argparse.ArgumentParser(description="Render exercise diagrams to SVG.")
    parser.add_argument("--catalogue", default=os.path.join(root, "data", "exercises.json"))
    parser.add_argument("--overrides", default=os.path.join(root, "data", "diagrams.json"))
    parser.add_argument("--out", default=os.path.join(root, "media", "diagrams"))
    parser.add_argument("--only", action="append", default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    catalogue = load_json(args.catalogue)
    overrides = load_json(args.overrides) if os.path.exists(args.overrides) else {}

    if args.check:
        missing = missing_diagrams(args.catalogue, args.out)
        if missing:
            print("missing %d diagram(s): %s" % (len(missing), ", ".join(missing[:10])))
            return 1
        print("OK: %d diagrams present" % len(catalogue))
        return 0

    os.makedirs(args.out, exist_ok=True)
    specs = resolve_specs(catalogue, overrides)
    written = 0
    for exercise in catalogue:
        if args.only and exercise["id"] not in args.only:
            continue
        spec = specs[exercise["id"]]
        enriched = dict(exercise, _variant=spec["variant"], _props=spec["props"])
        with open(os.path.join(args.out, exercise["id"] + ".svg"), "w",
                  encoding="utf-8") as fh:
            fh.write(render_svg(enriched))
        written += 1

    print("rendered %d diagram(s) into %s" % (written, args.out))
    for warning in WARNINGS:
        print("WARN %s" % warning)
    return 0


if __name__ == "__main__":
    sys.exit(main())
