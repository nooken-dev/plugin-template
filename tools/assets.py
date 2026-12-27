"""Generate small, self-contained assets for the Field Kit example."""

import binascii
import json
import math
import struct
import zlib

COLORS = {
    "navy": (0.04, 0.09, 0.12),
    "teal": (0.10, 0.48, 0.40),
    "cream": (0.92, 0.86, 0.65),
    "amber": (1.0, 0.49, 0.08),
}


class Glb:
    """An embedded glTF scene with a shared cube for each material."""

    def __init__(self):
        self.binary = bytearray()
        self.data = {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": []}],
            "nodes": [],
            "meshes": [],
            "materials": [],
            "bufferViews": [],
            "accessors": [],
        }
        # Six separate faces keep the normals flat on the edges.
        faces = [
            ((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
            ((0, 0, -1), [(1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)]),
            ((1, 0, 0), [(1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1)]),
            ((-1, 0, 0), [(-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)]),
            ((0, 1, 0), [(-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)]),
            ((0, -1, 0), [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)]),
        ]
        positions = [tuple(value / 2 for value in corner) for _, corners in faces for corner in corners]
        normals = [normal for normal, corners in faces for _ in corners]
        triangles = [(face * 4 + vertex,) for face in range(6) for vertex in (0, 1, 2, 0, 2, 3)]
        self.cube = {
            "attributes": {"POSITION": self.accessor(positions, "VEC3", bounds=True),
                           "NORMAL": self.accessor(normals, "VEC3")},
            "indices": self.accessor(triangles, "SCALAR", component=5123),
        }
        self.meshes = {}

    def accessor(self, rows, shape, *, component=5126, bounds=False):
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        offset = len(self.binary)
        values = [value for row in rows for value in row]
        code = {5123: "H", 5126: "f"}[component]
        self.binary.extend(struct.pack(f"<{len(values)}{code}", *values))
        views = self.data["bufferViews"]
        accessors = self.data["accessors"]
        entry = {"bufferView": len(views), "componentType": component, "count": len(rows), "type": shape}
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(self.binary) - offset})
        if bounds:
            entry["min"] = [min(column) for column in zip(*rows)]
            entry["max"] = [max(column) for column in zip(*rows)]
        accessors.append(entry)
        return len(accessors) - 1

    def node(self, name, position, parent=None, **fields):
        nodes = self.data["nodes"]
        index = len(nodes)
        nodes.append({"name": name, "translation": position, **fields})
        group = self.data["scenes"][0]["nodes"] if parent is None else nodes[parent].setdefault("children", [])
        group.append(index)
        return index

    def box(self, name, position, size, color, parent=None):
        if color not in self.meshes:
            index = len(self.data["meshes"])
            self.meshes[color] = index
            self.data["meshes"].append({"primitives": [{**self.cube, "material": index}]})
            self.data["materials"].append({"name": color, "pbrMetallicRoughness": {
                "baseColorFactor": [*COLORS[color], 1], "metallicFactor": 0, "roughnessFactor": 0.78,
            }})
        self.node(name, position, parent, scale=size, mesh=self.meshes[color])

    def clip(self, name, seconds, tracks):
        times = self.accessor([(0,), (seconds / 2,), (seconds,)], "SCALAR", bounds=True)
        samplers = []
        channels = []
        for node, path, keys in tracks:
            shape = "VEC4" if path == "rotation" else "VEC3"
            channels.append({"sampler": len(samplers), "target": {"node": node, "path": path}})
            samplers.append({"input": times, "output": self.accessor(keys, shape), "interpolation": "LINEAR"})
        self.data.setdefault("animations", []).append({"name": name, "samplers": samplers, "channels": channels})

    def encode(self):
        self.binary.extend(b"\0" * (-len(self.binary) % 4))
        self.data["buffers"] = [{"byteLength": len(self.binary)}]
        document = json.dumps(self.data, separators=(",", ":")).encode("ascii")
        document += b" " * (-len(document) % 4)
        return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(document) + len(self.binary), len(document), b"JSON")
                + document + struct.pack("<I4s", len(self.binary), b"BIN\0") + self.binary)


def pip(animated):
    glb = Glb()
    body = glb.node("Pip", (0, 0, 0))
    head = glb.node("HeadPivot", (0, 0.73, 0), body)
    glb.box("Vest", (0, 0.55, 0), (0.36, 0.34, 0.24), "teal", body)
    glb.box("ChestPanel", (0, 0.57, 0.13), (0.15, 0.12, 0.04), "cream", body)
    glb.box("Head", (0, 0.13, 0), (0.39, 0.25, 0.28), "cream", head)
    glb.box("Visor", (0, 0.14, 0.14), (0.31, 0.12, 0.04), "navy", head)
    glb.box("Antenna", (0.13, 0.28, 0), (0.05, 0.12, 0.05), "amber", head)
    glb.node("HeadSocket", (0, 0.07, 0), head)
    glb.node("BodySocket", (0, 0.65, 0.15), body)
    glb.node("CarrySocket", (0, 0.57, 0.28), body)

    arms = []
    legs = []
    for side, sign in (("Left", -1), ("Right", 1)):
        arm = glb.node(side + "Shoulder", (sign * 0.24, 0.67, 0), body)
        leg = glb.node(side + "Hip", (sign * 0.10, 0.40, 0), body)
        arms.append(arm)
        legs.append(leg)
        glb.box(side + "Arm", (0, -0.115, 0), (0.11, 0.27, 0.12), "teal", arm)
        glb.box(side + "Leg", (0, -0.18, 0), (0.12, 0.33, 0.14), "teal", leg)
        glb.box(side + "Boot", (0, -0.36, 0.025), (0.15, 0.08, 0.19), "navy", leg)
        glb.box(side + "Eye", (sign * 0.075, 0.14, 0.165), (0.05, 0.045, 0.015), "amber", head)
        glb.node(side + "WristSocket", (0, -0.22, 0), arm)
    glb.node("PhoneSocket", (0, -0.26, 0.035), arms[1])

    if animated:
        animate_pip(glb, body, head, arms, legs)
    return glb.encode()


def animate_pip(glb, body, head, arms, legs):
    def rotate(node, angles, axis="x"):
        # glTF expects a unit quaternion in x, y, z, w order.
        keys = []
        for angle in angles:
            half = math.radians(angle) / 2
            vector = [0, 0, 0, math.cos(half)]
            vector["xyz".index(axis)] = math.sin(half)
            keys.append(vector)
        return node, "rotation", keys

    def lift(heights):
        return body, "translation", [(0, height, 0) for height in heights]

    for name, seconds, stride, carrying in [
        ("walk", 0.8, 22, False), ("run", 0.48, 37, False),
        ("carry_walk", 0.8, 19, True), ("carry_run", 0.48, 30, True),
    ]:
        left_swing = (-stride, stride, -stride)
        right_swing = (stride, -stride, stride)
        glb.clip(name, seconds, [rotate(legs[0], left_swing), rotate(legs[1], right_swing),
                                 rotate(arms[0], (-65, -67, -65) if carrying else right_swing),
                                 rotate(arms[1], (-65, -67, -65) if carrying else left_swing)])

    for name, seconds, head_angles, right_arm, height in [
        ("idle", 1.4, (-3, 3, -3), (0, 3, 0), (0, 0.015, 0)),
        ("carry", 1.2, (0, -4, 0), (-65, -67, -65), (0, 0.012, 0)),
        ("sit", 1.3, (0, 4, 0), (-5, -8, -5), (-0.21, -0.21, -0.21)),
        ("work", 0.55, (12, 15, 12), (-72, -83, -72), (-0.21, -0.21, -0.21)),
        ("phone", 1.0, (12, 20, 12), (-100, -105, -100), (0, 0, 0)),
        ("inspect_wrist", 0.9, (12, 22, 12), (-80, -82, -80), (0, 0, 0)),
        ("wave", 0.8, (-6, 0, -6), (-135, -165, -135), (0, 0.02, 0)),
        ("joy", 0.6, (-5, -14, -5), (-35, -120, -35), (0, 0.10, 0)),
        ("thinking", 1.5, (7, -7, 7), (-55, -63, -55), (0, 0, 0)),
        ("sleepy", 1.8, (17, 28, 17), (2, 4, 2), (0, -0.025, 0)),
    ]:
        tracks = [rotate(head, head_angles), rotate(arms[1], right_arm), lift(height)]
        if name == "carry":
            tracks.append(rotate(arms[0], right_arm))
        if name in ("sit", "work"):
            tracks.extend(rotate(leg, (-85, -85, -85)) for leg in legs)
        glb.clip(name, seconds, tracks)
        if name in ("phone", "wave", "joy", "thinking", "sleepy"):
            seated = [rotate(head, head_angles), rotate(arms[1], right_arm),
                      lift(tuple(-0.21 + value for value in height))]
            seated.extend(rotate(leg, (-85, -85, -85)) for leg in legs)
            glb.clip(name + "_sit", seconds, seated)

    for name, seconds, angles in [
        ("pickup", 0.65, (0, -84, -65)), ("stow", 0.50, (-65, -40, 0)),
        ("tap", 0.35, (0, -78, 0)), ("place", 0.60, (-65, -82, 0)),
        ("move", 0.6, (0, -95, 0)), ("hang", 0.6, (0, -150, 0)),
        ("build", 0.5, (0, -112, 0)), ("message", 0.7, (0, -100, 0)),
        ("greet", 0.7, (0, -155, 0)), ("travel", 0.8, (0, -36, 0)),
    ]:
        glb.clip(name, seconds, [rotate(arms[1], angles)])
    glb.clip("sit_down", 0.6, [lift((0, -0.09, -0.21)), *(rotate(leg, (0, -45, -85)) for leg in legs)])
    glb.clip("stand_up", 0.6, [lift((-0.21, -0.09, 0)), *(rotate(leg, (-85, -45, 0)) for leg in legs)])


def beacon_icon():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", binascii.crc32(tag + data))

    rows = bytearray()
    for y in range(48):
        rows.append(0)  # PNG filter method for this scanline.
        for x in range(48):
            rgb = (19, 55, 49)
            if 12 <= x < 36 and 34 <= y < 39:
                rgb = (232, 217, 169)
            elif 20 <= x < 28 and 18 <= y < 34:
                rgb = (114, 205, 178)
            elif abs(x - 24) + abs(y - 14) <= 7:
                rgb = (255, 186, 78)
            rows.extend(rgb)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 48, 48, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def field_kit_assets():
    beacon = Glb()
    beacon.box("Base", (0, 0.07, 0), (0.54, 0.14, 0.46), "teal")
    beacon.box("Pole", (0, 0.39, 0), (0.15, 0.55, 0.15), "cream")
    beacon.box("Lamp", (0, 0.72, 0), (0.26, 0.19, 0.26), "amber")
    beacon.box("Cap", (0, 0.84, 0), (0.32, 0.06, 0.32), "navy")

    wrist = Glb()
    wrist.box("WristPlate", (0, 0.028, 0), (0.10, 0.065, 0.085), "teal")
    wrist.box("WristLamp", (0, 0.064, 0), (0.048, 0.014, 0.048), "amber")

    visor = Glb()
    visor.box("VisorBand", (0, 0.17, 0.15), (0.35, 0.065, 0.12), "teal")
    visor.box("VisorLamp", (0.09, 0.19, 0.216), (0.06, 0.05, 0.024), "amber")

    return {
        "assets/beacon.png": beacon_icon(),
        "assets/beacon.glb": beacon.encode(),
        "assets/pip-static.glb": pip(animated=False),
        "assets/pip.glb": pip(animated=True),
        "assets/wrist-badge.glb": wrist.encode(),
        "assets/visor.glb": visor.encode(),
    }
