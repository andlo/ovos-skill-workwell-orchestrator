# Copyright 2026 Andreas Lorensen
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Generate the WorkWell exercise illustrations (SVG) in Emkay's style.

Style: line art on a transparent background, meant for a dark screen.
White lines, grey (#555) for secondary parts, Emkay blue (#22a7f0) for
movement and "feel it here". The face is Emkay's: ring eyes with a white
upper arc and a small smile; the eyes squint now and then, like ovos-visage.
No text in the images, so they work in every language.
"""
import math
import sys
from pathlib import Path

WHITE, GREY, BLUE = "#fff", "#555", "#22a7f0"
PIVOT = (200, 180)  # base of the neck; the head turns around this point

STYLE = """
.blink { animation: blink 6s infinite; transform-box: fill-box; transform-origin: center; }
@keyframes blink { 0%, 90%, 100% { transform: scaleY(1); } 93% { transform: scaleY(.35); } 96% { transform: scaleY(1); } }
"""


def svg(body, extra_style=""):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" '
        'fill="none" stroke-linecap="round" stroke-linejoin="round">'
        f"<style>{STYLE}{extra_style}</style>{body}</svg>\n"
    )


def face(cx, cy, r):
    """Emkay's face: head circle, ring eyes and a smile, scaled to r."""
    s = r / 46
    ex, ey, er = 17 * s, -4 * s, 9 * s
    eyes = ""
    for x in (cx - ex, cx + ex):
        eyes += (
            f'<g class="blink"><circle cx="{x:.1f}" cy="{cy + ey:.1f}" r="{er:.1f}" '
            f'stroke="{GREY}" stroke-width="{5 * s:.1f}"/>'
            f'<path d="M{x - er:.1f} {cy + ey:.1f}a{er:.1f} {er:.1f} 0 0 1 {2 * er:.1f} 0" '
            f'stroke="{WHITE}" stroke-width="{5 * s:.1f}"/></g>'
        )
    smile = (
        f'<path d="M{cx - 10 * s:.1f} {cy + 18 * s:.1f}q{10 * s:.1f} {7 * s:.1f} {20 * s:.1f} 0" '
        f'stroke="{WHITE}" stroke-width="{5 * s:.1f}"/>'
    )
    head = (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#000" '
        f'stroke="{WHITE}" stroke-width="{8 * s:.1f}"/>'
    )
    return head + eyes + smile


def seated_body():
    """A person sitting on a chair, seen from the front, hands on the knees."""
    chair = (
        f'<g stroke="{GREY}" stroke-width="9">'
        '<path d="M122 304H278M138 304V382M262 304V382"/></g>'
    )
    legs = (
        f'<g stroke="{WHITE}" stroke-width="9" fill="#000">'
        '<rect x="150" y="294" width="44" height="32" rx="15"/>'
        '<rect x="206" y="294" width="44" height="32" rx="15"/>'
        '<path d="M166 326V372M234 326V372M152 375H178M222 375H248"/></g>'
    )
    torso = (
        f'<path d="M158 300C154 270 150 242 152 226Q154 206 176 202H224'
        f'Q246 206 248 226C250 242 246 270 242 300Z" fill="#000" '
        f'stroke="{WHITE}" stroke-width="9"/>'
    )
    arms = (
        f'<g stroke="{WHITE}" stroke-width="9">'
        '<path d="M154 216C118 240 120 290 164 304M246 216C282 240 280 290 236 304"/></g>'
        f'<g fill="{WHITE}"><circle cx="168" cy="305" r="7"/><circle cx="232" cy="305" r="7"/></g>'
    )
    neck = f'<path d="M200 202V176" stroke="{WHITE}" stroke-width="12"/>'
    return chair + legs + torso + arms + neck


def arrow_arc(radius, start_deg, end_deg, cx=PIVOT[0], cy=PIVOT[1]):
    """An arc around (cx, cy) with an arrowhead; 0 degrees is straight up,
    positive is clockwise (to the viewer's right)."""
    def point(deg):
        a = math.radians(deg)
        return cx + radius * math.sin(a), cy - radius * math.cos(a)

    x0, y0 = point(start_deg)
    x1, y1 = point(end_deg)
    sweep = 1 if end_deg > start_deg else 0
    large = 1 if abs(end_deg - start_deg) > 180 else 0
    a = math.radians(end_deg)
    sign = 1 if sweep else -1
    tx, ty = sign * math.cos(a), sign * math.sin(a)  # direction of travel
    nx, ny = -ty, tx
    wing = lambda k: (x1 - 16 * tx + k * 10 * nx, y1 - 16 * ty + k * 10 * ny)
    (ax, ay), (bx, by) = wing(1), wing(-1)
    return (
        f'<g class="cue" stroke="{BLUE}" stroke-width="7">'
        f'<path d="M{x0:.1f} {y0:.1f}A{radius} {radius} 0 {large} {sweep} {x1:.1f} {y1:.1f}"/>'
        f'<path d="M{ax:.1f} {ay:.1f}L{x1:.1f} {y1:.1f}L{bx:.1f} {by:.1f}"/></g>'
    )


def neck(tilt):
    """tilt: 0 = centre, +1 = to the viewer's right, -1 = to the left.

    The figure faces the user like a mirror, so "tilt to the right" is
    drawn towards the viewer's right: the user copies it with their right.
    """
    body = seated_body()
    if tilt == 0:
        return svg(body + f'<g>{face(200, 128, 46)}</g>')
    deg = 24 * tilt
    # the stretch is felt on the other side of the neck
    side = -tilt
    stretch = (
        f'<path class="cue" d="M{200 + side * 12} 200Q{200 + side * 34} 196 '
        f'{200 + side * 52} 206" stroke="{BLUE}" stroke-width="8" opacity=".9"/>'
    )
    extra = f"""
.head {{ transform-box: view-box; transform-origin: {PIVOT[0]}px {PIVOT[1]}px;
  animation: tilt 1.6s ease-in-out forwards; }}
@keyframes tilt {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate({deg}deg); }} }}
.cue {{ opacity: 0; animation: cue .6s 1.2s ease-out forwards; }}
@keyframes cue {{ to {{ opacity: 1; }} }}
"""
    return svg(
        body + stretch + f'<g class="head">{face(200, 128, 46)}</g>'
        + arrow_arc(122, 0, 30 * tilt),
        extra,
    )


def breathing(direction, seconds):
    """Emkay's face inside a disc that grows (in) or shrinks (out).

    The animation runs once over `seconds` and then stays, so it stays in
    step with the spoken counting even when speech takes a bit longer.
    """
    small, big = 0.62, 1.0
    a, b = (small, big) if direction == "in" else (big, small)
    extra = f"""
.breath {{ transform-box: view-box; transform-origin: 200px 200px;
  animation: breath {seconds}s ease-in-out forwards; }}
@keyframes breath {{ from {{ transform: scale({a}); }} to {{ transform: scale({b}); }} }}
"""
    body = (
        f'<circle cx="200" cy="200" r="176" stroke="#333" stroke-width="3" stroke-dasharray="4 10"/>'
        f'<g class="breath"><circle cx="200" cy="200" r="176" fill="{BLUE}" fill-opacity=".16" '
        f'stroke="{BLUE}" stroke-width="6"/></g>'
        + face(200, 200, 78)
    )
    return svg(body, extra)


def breathing_rest():
    """The resting state before and between breathing rounds."""
    body = (
        f'<circle cx="200" cy="200" r="176" stroke="#333" stroke-width="3" stroke-dasharray="4 10"/>'
        f'<circle cx="200" cy="200" r="109" fill="{BLUE}" fill-opacity=".16" '
        f'stroke="{BLUE}" stroke-width="4"/>'
        + face(200, 200, 78)
    )
    return svg(body)


# ---------------------------------------------------------------------------
# Side view: back exercise and "extend your arms"
# ---------------------------------------------------------------------------
# The figure sits at the front edge of the chair, facing right. Each pose
# lists the spine, the arm (shoulder to hand) and the centre of the head.
# Paths keep the same commands in every pose, so SMIL can morph between
# them (SMIL also runs inside <img> and in every browser, Safari included).

SIDE_POSES = {
    "center": {"spine": "M215 296Q214 251 216 206", "arm": "M216 214Q252 262 284 290",
               "hand": (284, 290), "head": (220, 166)},
    "round": {"spine": "M215 296Q176 250 230 216", "arm": "M230 224Q262 266 286 292",
              "hand": (286, 292), "head": (250, 186)},
    "arch": {"spine": "M215 296Q244 252 210 202", "arm": "M210 210Q250 262 284 290",
             "hand": (284, 290), "head": (216, 156)},
    "extend": {"spine": "M215 296Q214 251 216 206", "arm": "M216 214Q270 212 326 210",
               "hand": (326, 210), "head": (220, 166)},
}
MOVE = 'dur="1.6s" fill="freeze" calcMode="spline" keySplines=".45 0 .55 1"'


def profile_face(cx, cy, r=36):
    """Emkay's face seen from the side: one ring eye and the smile."""
    ex, ey, er = cx + 14, cy - 4, 7.5
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#000" stroke="{WHITE}" stroke-width="7"/>'
        f'<g class="blink"><circle cx="{ex}" cy="{ey}" r="{er}" stroke="{GREY}" stroke-width="4.5"/>'
        f'<path d="M{ex - er} {ey}a{er} {er} 0 0 1 {2 * er} 0" stroke="{WHITE}" stroke-width="4.5"/></g>'
        f'<path d="M{cx + 12} {cy + 16}q8 3 14 -4" stroke="{WHITE}" stroke-width="4.5"/>'
    )


def side(to, cue=True):
    """Seated side view, moving from the centre pose to the pose `to`."""
    a, b = SIDE_POSES["center"], SIDE_POSES[to]
    moving = to != "center"

    def morph(attr, x, y):
        return (f'<animate attributeName="{attr}" values="{x};{y}" {MOVE}/>'
                if moving and x != y else "")

    chair = (f'<g stroke="{GREY}" stroke-width="9">'
             '<path d="M118 304H252M130 304V382M240 304V382M130 304V194"/></g>')
    legs = (f'<g stroke="{WHITE}" stroke-width="11">'
            '<path d="M215 296H290V370"/><path d="M290 374H318" stroke-width="9"/></g>')
    spine_colour = (f'<animate attributeName="stroke" values="{WHITE};{BLUE}" begin="1.2s" '
                    'dur=".6s" fill="freeze"/>' if moving and cue and to != "extend" else "")
    spine = (f'<path d="{a["spine"]}" stroke="{WHITE}" stroke-width="13">'
             f'{morph("d", a["spine"], b["spine"])}{spine_colour}</path>')
    arm = (f'<path d="{a["arm"]}" stroke="{WHITE}" stroke-width="9">'
           f'{morph("d", a["arm"], b["arm"])}</path>')
    (hx, hy), (tx, ty) = a["hand"], b["hand"]
    hand = (f'<circle cx="{hx}" cy="{hy}" r="8" fill="{WHITE}">'
            f'{morph("cx", hx, tx)}{morph("cy", hy, ty)}</circle>')
    dx, dy = b["head"][0] - a["head"][0], b["head"][1] - a["head"][1]
    head_move = (f'<animateTransform attributeName="transform" type="translate" '
                 f'values="0 0;{dx} {dy}" {MOVE}/>' if moving and (dx or dy) else "")
    head = f'<g>{profile_face(*a["head"])}{head_move}</g>'
    return svg(chair + legs + spine + head + arm + hand)


# ---------------------------------------------------------------------------
# Close-up of the hands, seen by the user: wrist circles and open/close
# ---------------------------------------------------------------------------

def fist(cx, cy, mirror=1):
    """A fist seen from the back: four knuckles on top, the thumb inwards."""
    knuckles = "".join(
        f'<circle cx="{cx + dx}" cy="{cy - 24}" r="9" fill="#000" stroke="{WHITE}" stroke-width="6"/>'
        for dx in (-21, -7, 7, 21)
    )
    thumb = (f'<rect x="{cx + (12 if mirror > 0 else -32)}" y="{cy - 2}" width="20" height="22" '
             f'rx="10" fill="#000" stroke="{WHITE}" stroke-width="6"/>')
    return (
        f'<rect x="{cx - 32}" y="{cy - 26}" width="64" height="56" rx="20" fill="#000" '
        f'stroke="{WHITE}" stroke-width="8"/>' + knuckles + thumb
    )


def open_hand(cx, cy, mirror=1):
    """An open hand, fingers spread; `mirror` puts the thumb inwards."""
    fingers = "".join(
        f'<path d="M{cx + dx} {cy - 22}L{cx + dx * 1.6} {cy - 22 - ln}" stroke="{WHITE}" stroke-width="9"/>'
        for dx, ln in ((-18, 40), (-6, 50), (6, 50), (18, 42))
    )
    thumb = (f'<path d="M{cx + 28 * mirror} {cy}L{cx + 54 * mirror} {cy - 22}" '
             f'stroke="{WHITE}" stroke-width="9"/>')
    palm = (f'<rect x="{cx - 28}" y="{cy - 26}" width="56" height="52" rx="16" fill="#000" '
            f'stroke="{WHITE}" stroke-width="8"/>')
    return fingers + thumb + palm


def forearm(cx, cy):
    # runs off the bottom of the picture, so the arm can move as a whole
    return f'<path d="M{cx} {cy + 24}L{cx - (cx - 200) * .15} 440" stroke="{WHITE}" stroke-width="18"/>'


HANDS = ((112, 196), (288, 196))


def wrists_rotate(direction):
    """Both fists circle at the wrist; direction 1 = clockwise as the user
    sees their own hands, -1 = counter-clockwise."""
    sweep = 1 if direction > 0 else 0
    loop = f"M0 -12A12 12 0 1 {sweep} 0 12A12 12 0 1 {sweep} 0 -12"
    body = ""
    for i, (cx, cy) in enumerate(HANDS):
        body += (f'<g>{forearm(cx, cy)}{fist(cx, cy, 1 if i == 0 else -1)}'
                 f'<animateMotion path="{loop}" dur="2.4s" repeatCount="indefinite"/></g>')
        body += arrow_arc(66, -150 * direction, 150 * direction, cx, cy).replace(
            'class="cue" ', 'class="cue" stroke-opacity=".9" ')
    return svg(body)


def hands_open_close():
    """Hands open wide and close again, over and over."""
    body = ""
    for i, (cx, cy) in enumerate(HANDS):
        mirror = 1 if i == 0 else -1
        body += forearm(cx, cy)
        body += (f'<g>{fist(cx, cy, mirror)}<animate attributeName="opacity" values="1;0" '
                 'dur="2.4s" calcMode="discrete" repeatCount="indefinite"/></g>')
        body += (f'<g opacity="0">{open_hand(cx, cy, mirror)}<animate attributeName="opacity" '
                 'values="0;1" dur="2.4s" calcMode="discrete" repeatCount="indefinite"/></g>')
    return svg(body)


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    images = {
        "neck_center.svg": neck(0),
        "neck_tilt_right.svg": neck(1),
        "neck_tilt_left.svg": neck(-1),
        "seated_side.svg": side("center"),
        "back_round.svg": side("round"),
        "back_arch.svg": side("arch"),
        "wrist_extend.svg": side("extend"),
        "wrist_rotate_cw.svg": wrists_rotate(1),
        "wrist_rotate_ccw.svg": wrists_rotate(-1),
        "wrist_open_close.svg": hands_open_close(),
        "breathe_rest.svg": breathing_rest(),
        "breathe_in_4.svg": breathing("in", 4),
        "breathe_out_4.svg": breathing("out", 4),
        "breathe_out_6.svg": breathing("out", 6),
    }
    for name, text in images.items():
        (out / name).write_text(text)
        print(name, len(text), "bytes")
    return images


PREVIEW = ("neck_tilt_right.svg", "back_round.svg", "wrist_rotate_cw.svg",
           "wrist_extend.svg", "breathe_in_4.svg")


def preview(images):
    """One picture for the README: a few drawings side by side on black,
    still animated. Their styles do not clash, as each animation has its
    own name."""
    size = 220
    parts = "".join(
        images[name].replace("<svg ", f'<svg x="{i * size}" y="0" width="{size}" height="{size}" ', 1)
        for i, name in enumerate(PREVIEW)
    )
    width = size * len(PREVIEW)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {size}" '
            f'width="{width}" height="{size}"><rect width="{width}" height="{size}" '
            f'rx="16" fill="#000"/>{parts}</svg>\n')


if __name__ == "__main__":
    if sys.argv[1:] == ["--preview"]:
        root = Path(__file__).resolve().parent.parent
        made = main(root / "skill_workwell_orchestrator" / "gui" / "images")
        (root / "docs" / "images" / "illustrations.svg").write_text(preview(made))
        sys.exit()
    main(sys.argv[1] if len(sys.argv) > 1 else
         Path(__file__).resolve().parent.parent / "skill_workwell_orchestrator" / "gui" / "images")
