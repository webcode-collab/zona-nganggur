import argparse
import json
import math
import os
import shutil
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
os.environ.setdefault("VTK_DEFAULT_OPENGL_WINDOW", "vtkOSOpenGLRenderWindow")

import pyvista as pv

pv.OFF_SCREEN = True


def get_ffmpeg_exe():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "arialbd.ttf",
        "DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def buat_blok_batched(coords_list, size=(1.0, 1.0, 1.0)):
    if not coords_list:
        return None
    pts = np.array(coords_list, dtype=np.float32)
    cloud = pv.PolyData(pts)
    cube = pv.Cube(x_length=size[0], y_length=size[1], z_length=size[2])
    return cloud.glyph(geom=cube, scale=False, orient=False)


def tinggi_medan_blok(gx, gy):
    """Menghitung tinggi blok permukaan dunia secara konsisten untuk tanah, tanaman, dan karakter."""
    river_center = 1.5 + 1.5 * math.sin(gy * 0.24)
    dist_river = abs(gx - river_center)

    path_y = 6.8 - (gx + 14.0) * (16.3 / 45.0)
    dist_path = abs(gy - path_y)

    if dist_river < 1.85:
        return -1.45, True  # di sungai

    hill_h = 0.0
    if 8.0 <= gx <= 18.0:
        # Bukit Highland Bluff di sisi kanan-tengah dan latar belakang
        bump = max(0.0, 1.0 - ((gx - 13.0) / 5.2) ** 2)
        side_factor = min(1.0, max(0.0, (dist_path - 1.5) / 4.5))
        hill_h = round(bump * 3.2 * (0.35 + 0.65 * side_factor), 2)

    # Undulasi halus di padang & hutan
    undulasi = 0.22 * math.sin(gx * 0.22) * math.cos(gy * 0.25)
    if dist_path <= 1.55:
        return round(-0.45 + hill_h * 0.65, 2), False
    return round(-0.50 + hill_h + undulasi, 2), False


def bangun_dunia_minecraft(plotter):
    """Membangun dunia blok voxel 3D luas lintas 5 bioma dengan detail tinggi."""
    grass_blocks = []
    meadow_blocks = []
    dirt_blocks = []
    water_blocks = []
    water_foam = []
    bridge_wood = []
    bridge_rail = []
    path_cobble = []
    stone_cliffs = []
    tree_trunks = []
    tree_leaves_dark = []
    tree_leaves_bright = []
    glow_crystals_cyan = []
    glow_crystals_pink = []
    flowers_red = []
    flowers_yellow = []
    flowers_blue = []
    mushrooms_red = []
    lantern_posts = []
    arch_blocks = []

    rng = np.random.default_rng(108)

    for gx in range(-24, 40):
        for gy in range(-18, 16):
            top_z, is_river = tinggi_medan_blok(gx, gy)
            river_center = 1.5 + 1.5 * math.sin(gy * 0.24)
            dist_river = abs(gx - river_center)
            path_y = 6.8 - (gx + 14.0) * (16.3 / 45.0)
            dist_path = abs(gy - path_y)

            if is_river:
                dirt_blocks.append((gx, gy, -1.6))
                water_blocks.append((gx, gy, -0.55))
                if dist_river > 1.35:
                    water_foam.append((gx, gy, -0.12))
                if dist_path <= 1.85:
                    bridge_wood.append((gx, gy, 0.14))
                    bridge_wood.append((gx, gy - 0.9, 0.14))
                    bridge_wood.append((gx, gy + 0.9, 0.14))
            else:
                if dist_path <= 1.5:
                    path_cobble.append((gx, gy, top_z))
                    dirt_blocks.append((gx, gy, top_z - 0.9))
                else:
                    if gx >= 22:
                        meadow_blocks.append((gx, gy, top_z))
                    else:
                        grass_blocks.append((gx, gy, top_z))
                    dirt_blocks.append((gx, gy, top_z - 0.9))
                    if top_z > 0.6:
                        stone_cliffs.append((gx, gy, top_z - 1.8))

                # Dekorasi bioma di luar jalur setapak & sungai
                if dist_path > 2.3 and dist_river > 2.4:
                    r = rng.random()
                    if gx < 14 and r < 0.055:
                        # Pohon blok berlapis dengan batang & mahkota dua gradasi hijau
                        th_max = int(rng.integers(3, 6))
                        for th in range(1, th_max + 1):
                            tree_trunks.append((gx, gy, top_z + th))
                        base_l = top_z + th_max
                        for lx in range(-1, 2):
                            for ly in range(-1, 2):
                                for lz in range(0, 2):
                                    if abs(lx) + abs(ly) + lz <= 3:
                                        coord = (gx + lx, gy + ly, base_l + lz)
                                        if (lx + ly + lz) % 2 == 0:
                                            tree_leaves_dark.append(coord)
                                        else:
                                            tree_leaves_bright.append(coord)
                        tree_leaves_bright.append((gx, gy, base_l + 2))
                    elif 14 <= gx <= 23 and r < 0.085:
                        # Glowing Clearing: kristal bercahaya cyan & pink
                        if rng.random() < 0.6:
                            glow_crystals_cyan.append((gx, gy, top_z + 0.75))
                            glow_crystals_cyan.append((gx, gy, top_z + 1.35))
                        else:
                            glow_crystals_pink.append((gx, gy, top_z + 0.75))
                    elif r < 0.025 and gx < 10:
                        mushrooms_red.append((gx, gy, top_z + 0.62))
                    elif r < 0.13:
                        choice_f = rng.random()
                        if choice_f < 0.4:
                            flowers_yellow.append((gx, gy, top_z + 0.62))
                        elif choice_f < 0.75:
                            flowers_red.append((gx, gy, top_z + 0.62))
                        else:
                            flowers_blue.append((gx, gy, top_z + 0.62))
                    elif r < 0.155:
                        stone_cliffs.append((gx, gy, top_z + 0.75))

    # Pagar & tiang lentera di sepanjang jembatan sungai
    for bx in range(-1, 6):
        py = 6.8 - (bx + 14.0) * (16.3 / 45.0)
        rc = 1.5 + 1.5 * math.sin(py * 0.24)
        if abs(bx - rc) <= 2.2:
            for side in (-1.75, 1.75):
                bridge_rail.append((bx, py + side, 0.55))
                bridge_rail.append((bx, py + side, 0.95))
                if bx in (0, 3):
                    lantern_posts.append((bx, py + side, 1.35))
                    glow_crystals_cyan.append((bx, py + side, 1.85))

    # Gapura selamat datang di padang cerah (Sunny Meadow)
    arch_x = 27.0
    arch_y = 6.8 - (arch_x + 14.0) * (16.3 / 45.0)
    arch_z, _ = tinggi_medan_blok(arch_x, arch_y)
    for dz in range(1, 5):
        arch_blocks.append((arch_x, arch_y - 2.2, arch_z + dz))
        arch_blocks.append((arch_x, arch_y + 2.2, arch_z + dz))
    for dy_i in range(-2, 3):
        arch_blocks.append((arch_x, arch_y + dy_i, arch_z + 5))
    glow_crystals_pink.append((arch_x, arch_y, arch_z + 5.75))

    layers = [
        (grass_blocks, (1.02, 1.02, 1.02), "#43a047", 0.15, "#1b5e20"),
        (meadow_blocks, (1.02, 1.02, 1.02), "#7cb342", 0.18, "#33691e"),
        (dirt_blocks, (1.0, 1.0, 1.0), "#795548", 0.05, "#3e2723"),
        (path_cobble, (1.0, 1.0, 0.95), "#e6c27a", 0.12, "#8d6e63"),
        (stone_cliffs, (1.0, 1.0, 1.0), "#78909c", 0.20, "#37474f"),
        (water_blocks, (1.0, 1.0, 0.85), "#1e88e5", 0.55, "#0d47a1"),
        (water_foam, (0.65, 0.45, 0.14), "#e0f7fa", 0.65, "#80deea"),
        (bridge_wood, (1.0, 1.0, 0.24), "#c68b59", 0.22, "#5d4037"),
        (bridge_rail, (0.45, 0.22, 0.22), "#a16207", 0.20, "#451a03"),
        (lantern_posts, (0.28, 0.28, 0.55), "#475569", 0.35, "#0f172a"),
        (arch_blocks, (0.85, 0.85, 0.95), "#f59e0b", 0.30, "#78350f"),
        (tree_trunks, (0.82, 0.82, 1.0), "#5d4037", 0.10, "#271610"),
        (tree_leaves_dark, (1.04, 1.04, 1.04), "#2e7d32", 0.15, "#143d17"),
        (tree_leaves_bright, (1.04, 1.04, 1.04), "#4caf50", 0.20, "#1b5e20"),
        (glow_crystals_cyan, (0.58, 0.58, 0.92), "#22d3ee", 0.85, "#0891b2"),
        (glow_crystals_pink, (0.52, 0.52, 0.82), "#f472b6", 0.85, "#db2777"),
        (flowers_red, (0.34, 0.34, 0.34), "#ef4444", 0.30, "#7f1d1d"),
        (flowers_yellow, (0.34, 0.34, 0.34), "#facc15", 0.30, "#713f12"),
        (flowers_blue, (0.34, 0.34, 0.34), "#60a5fa", 0.30, "#1e3a8a"),
        (mushrooms_red, (0.42, 0.42, 0.35), "#dc2626", 0.35, "#fef2f2"),
    ]

    for coords, sz, color, spec, edge_c in layers:
        mesh = buat_blok_batched(coords, sz)
        if mesh is not None:
            plotter.add_mesh(
                mesh,
                color=color,
                smooth_shading=False,
                specular=spec,
                ambient=0.42,
                diffuse=0.78,
                show_edges=True,
                edge_color=edge_c,
                line_width=0.45,
            )

    # Matahari & awan 3D
    sun_cube = pv.Cube(center=(26.0, -24.0, 22.0), x_length=4.5, y_length=4.5, z_length=4.5)
    sun_actor = plotter.add_mesh(sun_cube, color="#fde047", ambient=0.95, diffuse=0.2)

    cloud_coords = [
        (-12, -11, 15.0), (-11, -11, 15.0), (-10, -11, 15.0), (-11, -10, 15.0),
        (5, -13, 16.5), (6, -13, 16.5), (7, -13, 16.5), (6, -12, 16.5),
        (19, -15, 15.5), (20, -15, 15.5), (21, -15, 15.5), (20, -14, 15.5),
    ]
    cloud_mesh = buat_blok_batched(cloud_coords, (1.45, 1.45, 0.78))
    cloud_actor = None
    if cloud_mesh is not None:
        cloud_actor = plotter.add_mesh(cloud_mesh, color="#f8fafc", ambient=0.88, diffuse=0.35)

    # Partikel blok melayang / kunang-kunang (8 butir aktif tiap frame)
    spark_actors = []
    spark_colors = ["#fde047", "#22d3ee", "#f472b6", "#a3e635", "#38bdf8", "#fb923c", "#facc15", "#c084fc"]
    for sc in spark_colors:
        sp = pv.Cube(x_length=0.22, y_length=0.22, z_length=0.22)
        spark_actors.append(plotter.add_mesh(sp, color=sc, ambient=0.95, diffuse=0.2))

    return sun_actor, cloud_actor, spark_actors


class KarakterBlok3D:
    """Karakter voxel bergaya Minecraft dengan ekspresi & animasi detail."""

    def __init__(self, plotter, jenis="rimba"):
        self.plotter = plotter
        self.jenis = jenis
        self.actors = {}

        if jenis == "rimba":
            parts = [
                ("head", (0.58, 0.58, 0.58), "#f4c29f"),
                ("hat_top", (0.64, 0.64, 0.20), "#16a34a"),
                ("hat_brim", (0.80, 0.80, 0.08), "#15803d"),
                ("hat_band", (0.62, 0.62, 0.07), "#facc15"),
                ("eye_w_l", (0.14, 0.08, 0.14), "#ffffff"),
                ("eye_w_r", (0.14, 0.08, 0.14), "#ffffff"),
                ("eye_p_l", (0.08, 0.09, 0.10), "#0f172a"),
                ("eye_p_r", (0.08, 0.09, 0.10), "#0f172a"),
                ("brow_l", (0.15, 0.09, 0.05), "#451a03"),
                ("brow_r", (0.15, 0.09, 0.05), "#451a03"),
                ("smile", (0.20, 0.08, 0.05), "#be123c"),
                ("torso", (0.56, 0.34, 0.68), "#0284c7"),
                ("scarf", (0.60, 0.38, 0.12), "#f97316"),
                ("backpack", (0.44, 0.22, 0.48), "#d97706"),
                ("arm_l", (0.20, 0.22, 0.62), "#38bdf8"),
                ("arm_r", (0.20, 0.22, 0.62), "#38bdf8"),
                ("leg_l", (0.24, 0.26, 0.64), "#1e3a8a"),
                ("leg_r", (0.24, 0.26, 0.64), "#1e3a8a"),
            ]
        else:
            parts = [
                ("head", (0.48, 0.52, 0.44), "#f97316"),
                ("snout", (0.26, 0.24, 0.20), "#fff7ed"),
                ("nose", (0.10, 0.08, 0.08), "#0f172a"),
                ("tongue", (0.10, 0.12, 0.05), "#fb7185"),
                ("ear_l", (0.15, 0.13, 0.22), "#ea580c"),
                ("ear_r", (0.15, 0.13, 0.22), "#ea580c"),
                ("eye_l", (0.10, 0.07, 0.10), "#0f172a"),
                ("eye_r", (0.10, 0.07, 0.10), "#0f172a"),
                ("torso", (0.42, 0.68, 0.36), "#fb923c"),
                ("spot", (0.24, 0.26, 0.38), "#fff7ed"),
                ("collar", (0.46, 0.14, 0.40), "#22c55e"),
                ("bell", (0.11, 0.11, 0.11), "#fde047"),
                ("tail", (0.17, 0.38, 0.17), "#fed7aa"),
                ("leg_fl", (0.14, 0.14, 0.34), "#ea580c"),
                ("leg_fr", (0.14, 0.14, 0.34), "#ea580c"),
                ("leg_bl", (0.14, 0.14, 0.34), "#ea580c"),
                ("leg_br", (0.14, 0.14, 0.34), "#ea580c"),
            ]

        for name, (lx, ly, lz), color in parts:
            cube = pv.Cube(x_length=lx, y_length=ly, z_length=lz)
            actor = plotter.add_mesh(
                cube,
                color=color,
                ambient=0.45,
                diffuse=0.78,
                specular=0.18,
                show_edges=True,
                edge_color="#111827",
                line_width=0.42,
            )
            self.actors[name] = actor

    def _set_part(self, name, wx, wy, wz, yaw_deg, local_dx, local_dy, local_dz, pitch_deg=0.0):
        rad = math.radians(yaw_deg)
        cos_y = math.cos(rad)
        sin_y = math.sin(rad)
        rx = local_dx * cos_y - local_dy * sin_y
        ry = local_dx * sin_y + local_dy * cos_y
        actor = self.actors[name]
        actor.SetPosition(wx + rx, wy + ry, wz + local_dz)
        actor.SetOrientation(pitch_deg * cos_y, pitch_deg * sin_y, yaw_deg)

    def update(self, wx, wy, wz, yaw_deg, t, action="walk_energetic", emotion="joyful"):
        brow_lift = 0.04 if emotion in ("surprised", "curious") else (-0.01 if emotion == "determined" else 0.01)
        if self.jenis == "rimba":
            is_dance = "dance" in action
            speed = 10.5 if (is_dance or "energetic" in action) else 6.5
            swing = math.sin(t * speed) * 0.26
            bob = abs(math.sin(t * speed)) * 0.09 + (abs(math.sin(t * 7.5)) * 0.22 if is_dance else 0.0)
            arm_raise = 0.30 if ("point" in action or is_dance) else 0.0
            spin = (t * 160.0) if is_dance else 0.0

            base_z = wz + bob
            body_yaw = yaw_deg + spin
            self._set_part("leg_l", wx, wy, base_z, body_yaw, -0.14, swing * 0.65, 0.32, math.degrees(swing))
            self._set_part("leg_r", wx, wy, base_z, body_yaw, 0.14, -swing * 0.65, 0.32, math.degrees(-swing))
            self._set_part("torso", wx, wy, base_z, body_yaw, 0.0, 0.0, 0.98)
            self._set_part("scarf", wx, wy, base_z, body_yaw, 0.0, 0.0, 1.29)
            self._set_part("backpack", wx, wy, base_z, body_yaw, 0.0, -0.26, 1.02)
            self._set_part("arm_l", wx, wy, base_z + arm_raise * 0.15, body_yaw, -0.39, -swing * 0.7, 0.98, math.degrees(-swing - arm_raise * 1.6))
            self._set_part("arm_r", wx, wy, base_z + arm_raise * 0.2, body_yaw, 0.39, swing * 0.7 + arm_raise * 0.2, 0.98, math.degrees(swing + arm_raise * 2.1))

            head_yaw = yaw_deg + (math.sin(t * 4.5) * 22.0 if "look" in action else math.sin(t * 2.8) * 6.0)
            self._set_part("head", wx, wy, base_z, head_yaw, 0.0, 0.0, 1.61)
            self._set_part("hat_top", wx, wy, base_z, head_yaw, 0.0, 0.0, 1.96)
            self._set_part("hat_brim", wx, wy, base_z, head_yaw, 0.0, 0.06, 1.85)
            self._set_part("hat_band", wx, wy, base_z, head_yaw, 0.0, 0.0, 1.88)
            self._set_part("eye_w_l", wx, wy, base_z, head_yaw, -0.14, 0.28, 1.63)
            self._set_part("eye_w_r", wx, wy, base_z, head_yaw, 0.14, 0.28, 1.63)
            self._set_part("eye_p_l", wx, wy, base_z, head_yaw, -0.14, 0.30, 1.62)
            self._set_part("eye_p_r", wx, wy, base_z, head_yaw, 0.14, 0.30, 1.62)
            self._set_part("brow_l", wx, wy, base_z, head_yaw, -0.14, 0.29, 1.72 + brow_lift)
            self._set_part("brow_r", wx, wy, base_z, head_yaw, 0.14, 0.29, 1.72 + brow_lift)
            self._set_part("smile", wx, wy, base_z, head_yaw, 0.0, 0.29, 1.48)
        else:
            is_leap = ("leap" in action or "bound" in action or "hop" in action)
            hop_freq = 11.0 if is_leap else 8.0
            hop = abs(math.sin(t * hop_freq)) * (0.30 if is_leap else 0.13)
            stride = math.sin(t * hop_freq) * 0.18
            wag = math.sin(t * 16.0) * 26.0
            spin = (t * 210.0) if "spin" in action else 0.0
            base_z = wz + hop
            body_yaw = yaw_deg + spin

            self._set_part("leg_fl", wx, wy, base_z, body_yaw, -0.13, 0.22 + stride, 0.17)
            self._set_part("leg_fr", wx, wy, base_z, body_yaw, 0.13, 0.22 - stride, 0.17)
            self._set_part("leg_bl", wx, wy, base_z, body_yaw, -0.13, -0.22 - stride, 0.17)
            self._set_part("leg_br", wx, wy, base_z, body_yaw, 0.13, -0.22 + stride, 0.17)
            self._set_part("torso", wx, wy, base_z, body_yaw, 0.0, 0.0, 0.48)
            self._set_part("spot", wx, wy, base_z, body_yaw, 0.0, -0.05, 0.50)
            self._set_part("collar", wx, wy, base_z, body_yaw, 0.0, 0.29, 0.50)
            self._set_part("bell", wx, wy, base_z, body_yaw, 0.0, 0.48, 0.40)
            self._set_part("tail", wx, wy, base_z, body_yaw + wag, 0.0, -0.48, 0.60, 28.0)
            self._set_part("head", wx, wy, base_z, body_yaw, 0.0, 0.44, 0.72)
            self._set_part("snout", wx, wy, base_z, body_yaw, 0.0, 0.72, 0.64)
            self._set_part("nose", wx, wy, base_z, body_yaw, 0.0, 0.83, 0.70)
            self._set_part("tongue", wx, wy, base_z, body_yaw, 0.0, 0.76, 0.54)
            self._set_part("ear_l", wx, wy, base_z, body_yaw + wag * 0.35, -0.16, 0.40, 1.00)
            self._set_part("ear_r", wx, wy, base_z, body_yaw - wag * 0.35, 0.16, 0.40, 1.00)
            self._set_part("eye_l", wx, wy, base_z, body_yaw, -0.13, 0.69, 0.78)
            self._set_part("eye_r", wx, wy, base_z, body_yaw, 0.13, 0.69, 0.78)


def terapkan_suasana_bioma(plotter, zone, sun_actor, cloud_actor, spark_actors, rx, ry, rz, t):
    """Menyesuaikan langit, cahaya, awan, & partikel sesuai zona petualangan."""
    if zone == "glowing_clearing":
        plotter.set_background("#3b0764", top="#0f172a")
        if sun_actor:
            sun_actor.GetProperty().SetColor("#f472b6")
    elif zone == "river_bridge":
        plotter.set_background("#38bdf8", top="#0284c7")
        if sun_actor:
            sun_actor.GetProperty().SetColor("#fef08a")
    elif zone == "highland_bluff":
        plotter.set_background("#7dd3fc", top="#1d4ed8")
        if sun_actor:
            sun_actor.GetProperty().SetColor("#fde047")
    elif zone == "sunny_meadow":
        plotter.set_background("#bae6fd", top="#0ea5e9")
        if sun_actor:
            sun_actor.GetProperty().SetColor("#fde047")
    else:
        plotter.set_background("#60a5fa", top="#1e3a8a")
        if sun_actor:
            sun_actor.GetProperty().SetColor("#fde047")

    if cloud_actor:
        cloud_actor.SetPosition(math.sin(t * 0.25) * 2.5, math.cos(t * 0.2) * 1.2, 0.0)

    for idx, sp in enumerate(spark_actors):
        ang = t * 1.8 + idx * (math.pi * 2.0 / len(spark_actors))
        rad = 1.6 + 0.8 * math.sin(t * 1.2 + idx)
        sx = rx + math.cos(ang) * rad
        sy = ry + math.sin(ang) * rad
        sz = rz + 1.1 + 0.65 * math.sin(t * 2.6 + idx * 1.3)
        sp.SetPosition(sx, sy, sz)
        sp.SetOrientation(t * 95.0 + idx * 40.0, t * 70.0, idx * 25.0)


def overlay_hud_dan_lirik(img_np, song_title, section, zone, subtitle, progress_ratio, font_title, font_sub):
    pil_img = Image.fromarray(img_np).convert("RGBA")
    w, h = pil_img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    zone_label = zone.replace("_", " ").title()
    badge_text = f"♪ {song_title}  •  {section} ({zone_label})"
    box_w = min(w - 48, max(320, len(badge_text) * 10 + 44))
    draw.rounded_rectangle([24, 20, 24 + box_w, 64], radius=14, fill=(15, 23, 42, 195), outline=(250, 204, 21, 180), width=1)
    draw.text((40, 31), badge_text[:72], font=font_title, fill=(250, 204, 21, 255))

    if subtitle:
        bar_top = h - 112
        bar_bot = h - 24
        draw.rounded_rectangle([64, bar_top, w - 64, bar_bot], radius=18, fill=(15, 23, 42, 215), outline=(56, 189, 248, 225), width=2)

        words = subtitle.split()
        lines = []
        cur = ""
        for wd in words:
            test = (cur + " " + wd).strip()
            if len(test) <= 60:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        lines = lines[:2]

        total_text_h = len(lines) * 32
        start_y = bar_top + ((bar_bot - bar_top) - total_text_h) // 2 - 2
        for idx, ln in enumerate(lines):
            bbox = draw.textbbox((0, 0), ln, font=font_sub)
            tw = bbox[2] - bbox[0]
            tx = (w - tw) // 2
            ty = start_y + idx * 32
            draw.text((tx + 2, ty + 2), ln, font=font_sub, fill=(0, 0, 0, 230))
            draw.text((tx, ty), ln, font=font_sub, fill=(255, 255, 255, 255))

    prog_w = int(w * max(0.0, min(1.0, progress_ratio)))
    draw.rectangle([0, h - 6, prog_w, h], fill=(34, 197, 94, 245))

    combined = Image.alpha_composite(pil_img, overlay).convert("RGB")
    return np.asarray(combined)


def tentukan_kamera(cam_mode, rx, ry, rz, t, seg_progress):
    if cam_mode == "crane_reveal":
        cam_pos = (rx - 7.8 + seg_progress * 3.2, ry + 8.8, rz + 6.8 - seg_progress * 1.6)
        focal = (rx + 1.5, ry - 0.5, rz + 1.0)
    elif cam_mode == "over_shoulder_track":
        cam_pos = (rx - 4.0, ry + 3.3, rz + 2.5)
        focal = (rx + 3.6, ry - 1.2, rz + 0.95)
    elif cam_mode == "dynamic_arc":
        ang = -0.60 + seg_progress * 1.25
        dist = 6.0
        cam_pos = (rx + math.sin(ang) * dist - 1.4, ry + math.cos(ang) * dist, rz + 3.1)
        focal = (rx + 0.8, ry - 0.3, rz + 1.0)
    elif cam_mode == "low_hero_angle":
        cam_pos = (rx + 3.6, ry + 4.2, rz + 1.35)
        focal = (rx - 0.5, ry + 0.2, rz + 1.3)
    else:
        cam_pos = (rx - 5.2, ry + 5.8, rz + 3.4 + math.sin(t * 1.5) * 0.2)
        focal = (rx + 1.2, ry - 0.4, rz + 1.0)
    return cam_pos, focal


def cari_segmen_aktif(segments, t):
    for seg in segments:
        if seg["start"] <= t <= seg["end"]:
            return seg
    return segments[-1]


def render_klip_3d(storyboard_path, audio_path, out_mp4, fps=16, width=1280, height=720):
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    total_dur = max(10.0, float(sb.get("audio_duration_sec", 180.0)))
    segments = sb.get("segments", [])
    song_title = sb.get("song_title", "Petualangan Dunia Blok")

    plotter = pv.Plotter(off_screen=True, window_size=(width, height))
    plotter.set_background("#60a5fa", top="#1d4ed8")
    plotter.enable_anti_aliasing("ssaa")

    sun_actor, cloud_actor, spark_actors = bangun_dunia_minecraft(plotter)
    rimba = KarakterBlok3D(plotter, jenis="rimba")
    kiko = KarakterBlok3D(plotter, jenis="kiko")

    font_title = load_font(20)
    font_sub = load_font(26)

    ffmpeg_bin = get_ffmpeg_exe()
    total_frames = int(math.ceil(total_dur * fps))

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}",
        "-r", str(fps),
        "-i", "-",
        "-i", audio_path,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        out_mp4,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame_idx in range(total_frames):
            t = frame_idx / float(fps)
            seg = cari_segmen_aktif(segments, t)
            seg_span = max(0.1, float(seg["end"]) - float(seg["start"]))
            alpha = max(0.0, min(1.0, (t - float(seg["start"])) / seg_span))

            rp0 = seg.get("rimba_pos", [-14.0, 0.0, 6.8])
            rp1 = seg.get("rimba_target", [-9.5, 0.0, 5.2])
            rx = rp0[0] + (rp1[0] - rp0[0]) * alpha
            ry = rp0[2] + (rp1[2] - rp0[2]) * alpha
            ground_rz, in_river = tinggi_medan_blok(rx, ry)
            rz = ground_rz + 0.52 + (0.28 if in_river else 0.0)
            ryaw = math.degrees(math.atan2(-(rp1[0] - rp0[0]), (rp1[2] - rp0[2])))

            kp0 = seg.get("kiko_pos", [-12.8, 0.0, 7.4])
            kp1 = seg.get("kiko_target", [-8.4, 0.0, 5.8])
            kx = kp0[0] + (kp1[0] - kp0[0]) * alpha + math.sin(t * 2.5) * 0.25
            ky = kp0[2] + (kp1[2] - kp0[2]) * alpha + math.cos(t * 2.5) * 0.25
            ground_kz, in_river_k = tinggi_medan_blok(kx, ky)
            kz = ground_kz + 0.52 + (0.28 if in_river_k else 0.0)
            kyaw = math.degrees(math.atan2(-(kp1[0] - kp0[0]), (kp1[2] - kp0[2])))

            terapkan_suasana_bioma(
                plotter,
                seg.get("zone", "forest_path"),
                sun_actor,
                cloud_actor,
                spark_actors,
                rx,
                ry,
                rz,
                t,
            )
            rimba.update(rx, ry, rz, ryaw, t, seg.get("rimba_action", "walk_energetic"), seg.get("emotion", "joyful"))
            kiko.update(kx, ky, kz, kyaw, t, seg.get("kiko_action", "bound_playful"), seg.get("emotion", "joyful"))

            cam_pos, focal = tentukan_kamera(seg.get("camera", "follow_walk"), rx, ry, rz, t, alpha)
            plotter.camera_position = [cam_pos, focal, (0.0, 0.0, 1.0)]

            raw_img = plotter.screenshot(return_img=True)
            final_img = overlay_hud_dan_lirik(
                raw_img,
                song_title,
                seg.get("section", "Petualangan"),
                seg.get("zone", "forest_path"),
                seg.get("subtitle", ""),
                t / total_dur,
                font_title,
                font_sub,
            )
            proc.stdin.write(final_img.tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
        ret = proc.wait()
        plotter.close()
        if ret != 0:
            raise RuntimeError(f"FFmpeg gagal saat menyusun video 3D (exit code {ret})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Renderer Dunia Blok 3D Rimba & Kiko")
    parser.add_argument("--storyboard", required=True, help="Path file JSON storyboard dari Nana")
    parser.add_argument("--audio", required=True, help="Path file audio lagu (.mp3/.wav)")
    parser.add_argument("--out", required=True, help="Path output video MP4 HD")
    parser.add_argument("--fps", type=int, default=16, help="Frame rate render 3D")
    args = parser.parse_args()

    render_klip_3d(args.storyboard, args.audio, args.out, fps=args.fps)
