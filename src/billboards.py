"""City advertising billboards throughout Skopje: 100 crazy Macedonian ads, with big billboards cycling every 5s."""
import math
import os
import pyray as rl
import raylib as RL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AD_DIR = os.path.join(ROOT, "assets", "billboards")
CYCLE_S = 5.0


class Billboards:
    """Places static (small) and 5s-cycling (big) billboards along boulevards; lazy-loads only visible textures."""

    def __init__(self, world):
        self.items = []                     # (x, y, z, yaw, w, h, big, seed)
        self._tex = {}                      # ad_idx -> Texture2D
        self._ad_files = []
        if os.path.isdir(AD_DIR):
            self._ad_files = sorted(
                os.path.join(AD_DIR, f) for f in os.listdir(AD_DIR) if f.lower().endswith(".png")
            )
        self._place(world)

    def _place(self, world):
        edges = getattr(world, "edges", None) or ()
        seen = set()
        idx = 0
        for e in edges:
            if e.get("bridge") or e.get("tunnel") or e.get("len", 0.0) < 35.0:
                continue
            pts = e.get("pts")
            if not pts or len(pts) < 2:
                continue
            # Sample along major/medium streets, spaced at least 95 m apart
            mx, my = pts[len(pts) // 2]
            cell = (int(mx // 95), int(my // 95))
            if cell in seen:
                continue
            seen.add(cell)
            p0, p1 = pts[max(0, len(pts) // 2 - 1)], pts[min(len(pts) - 1, len(pts) // 2 + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dy)
            if ln < 1.0:
                continue
            tx, ty = dx / ln, dy / ln
            nx, ny = -ty, tx
            side = 1.0 if (idx & 1) == 0 else -1.0
            off = (e.get("w", 8.0) * 0.5) + 4.2
            bx, by = mx + nx * off * side, my + ny * off * side
            gy = world.ground_y(bx, by)
            yaw = math.atan2(ty, tx) + (math.pi * 0.5 if side > 0 else -math.pi * 0.5)
            big = (idx % 2) == 0            # half of billboards are big and cycle every 5s
            w, h = (6.4, 3.2) if big else (3.6, 1.8)
            self.items.append((bx, gy, by, yaw, w, h, big, idx))
            idx += 1
            if idx >= 180:
                break

    def _get_tex(self, ad_idx):
        if not self._ad_files:
            return None
        ad_idx %= len(self._ad_files)
        t = self._tex.get(ad_idx)
        if t is None:
            if len(self._tex) >= 36:
                old_k = next(iter(self._tex))
                rl.unload_texture(self._tex.pop(old_k))
            t = rl.load_texture(self._ad_files[ad_idx])
            if t.id:
                rl.set_texture_filter(t, rl.TEXTURE_FILTER_BILINEAR)
            self._tex[ad_idx] = t
        return t if t and t.id else None

    def draw(self, rect, mcx, mcz, t_game, dark=0.0):
        if not self.items or not self._ad_files:
            return
        x0, z0, x1, z1 = rect
        pole_col = rl.Color(52, 56, 64, 255)
        frame_col = rl.Color(34, 38, 44, 255)
        # Lit billboards glow gently at night
        lit = int(255 - 35 * dark)
        step = int(t_game // CYCLE_S)
        for bx, gy, bz, yaw, bw, bh, big, seed in self.items:
            if not (x0 <= bx <= x1 and z0 <= bz <= z1):
                continue
            if (bx - mcx) ** 2 + (bz - mcz) ** 2 > 180.0 ** 2:
                continue
            ad_idx = (step + seed * 7) % len(self._ad_files) if big else (seed * 13) % len(self._ad_files)
            tex = self._get_tex(ad_idx)
            if tex is None:
                continue
            base_h = 3.2 if big else 2.2
            # Support pole
            rl.draw_cylinder_ex(rl.Vector3(bx, gy, bz), rl.Vector3(bx, gy + base_h, bz),
                                0.22 if big else 0.14, 0.20 if big else 0.12, 6, pole_col)
            # Facing tangent vector along the billboard width
            rx, rz = -math.sin(yaw) * (bw * 0.5), math.cos(yaw) * (bw * 0.5)
            nx, nz = math.cos(yaw) * 0.08, math.sin(yaw) * 0.08
            y0, y1 = gy + base_h, gy + base_h + bh
            # Double-sided textured ad panel
            RL.rlSetTexture(tex.id)
            RL.rlBegin(RL.RL_QUADS)
            RL.rlColor4ub(lit, lit, lit, 255)
            # Front face
            RL.rlTexCoord2f(0.0, 1.0); RL.rlVertex3f(bx - rx + nx, y0, bz - rz + nz)
            RL.rlTexCoord2f(1.0, 1.0); RL.rlVertex3f(bx + rx + nx, y0, bz + rz + nz)
            RL.rlTexCoord2f(1.0, 0.0); RL.rlVertex3f(bx + rx + nx, y1, bz + rz + nz)
            RL.rlTexCoord2f(0.0, 0.0); RL.rlVertex3f(bx - rx + nx, y1, bz - rz + nz)
            # Back face
            RL.rlTexCoord2f(0.0, 1.0); RL.rlVertex3f(bx + rx - nx, y0, bz + rz - nz)
            RL.rlTexCoord2f(1.0, 1.0); RL.rlVertex3f(bx - rx - nx, y0, bz - rz - nz)
            RL.rlTexCoord2f(1.0, 0.0); RL.rlVertex3f(bx - rx - nx, y1, bz - rz - nz)
            RL.rlTexCoord2f(0.0, 0.0); RL.rlVertex3f(bx + rx - nx, y1, bz + rz - nz)
            RL.rlEnd()
            RL.rlSetTexture(0)
            # Top/bottom dark metal frame bars
            rl.draw_cylinder_ex(rl.Vector3(bx - rx, y1, bz - rz), rl.Vector3(bx + rx, y1, bz + rz), 0.08, 0.08, 4, frame_col)
            rl.draw_cylinder_ex(rl.Vector3(bx - rx, y0, bz - rz), rl.Vector3(bx + rx, y0, bz + rz), 0.08, 0.08, 4, frame_col)
