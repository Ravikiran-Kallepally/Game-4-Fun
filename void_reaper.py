#!/usr/bin/env python3
"""
╔═══════════════════════════════════════╗
║  V O I D   R E A P E R               ║
║  Neon Dungeon Roguelike               ║
╠═══════════════════════════════════════╣
║  WASD      — Move                     ║
║  Mouse     — Aim                      ║
║  LMB       — Shoot                    ║
║  SPACE     — Dash (invincible briefly)║
╚═══════════════════════════════════════╝
"""
import pygame, math, random, sys

pygame.init()

# ══════════════════════════════════════════
#  WINDOW
# ══════════════════════════════════════════
W, H   = 1280, 720
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("⚡  VOID REAPER")
clock  = pygame.time.Clock()
FPS    = 60

f_huge = pygame.font.Font(None, 112)
f_big  = pygame.font.Font(None, 64)
f_med  = pygame.font.Font(None, 38)
f_sm   = pygame.font.Font(None, 26)

# ══════════════════════════════════════════
#  COLOUR PALETTE
# ══════════════════════════════════════════
BG      = (  4,   3,  12)
GRID_C  = ( 12,   9,  26)
WALL_C  = ( 30,  18,  65)
DARK    = ( 20,  14,  42)

CYAN    = (  0, 220, 255)
PINK    = (255,   0, 190)
GREEN   = (  0, 255, 110)
ORANGE  = (255, 130,   0)
RED     = (255,  35,  55)
PURPLE  = (160,   0, 255)
GOLD    = (255, 210,   0)
WHITE   = (255, 255, 255)
TEAL    = (  0, 210, 180)

# ══════════════════════════════════════════
#  ROOM GEOMETRY
# ══════════════════════════════════════════
RX, RY = 55, 95            # top-left of play area
RW, RH = W - 110, H - 140  # 1170 × 485

def in_room(x, y, margin=0):
    return (RX + margin < x < RX + RW - margin and
            RY + margin < y < RY + RH - margin)

def clamp_room(x, y, margin):
    return (max(RX + margin, min(RX + RW - margin, x)),
            max(RY + margin, min(RY + RH - margin, y)))

# ══════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════
def clamp(v, lo, hi):          return max(lo, min(hi, v))
def dist(ax, ay, bx, by):      return math.hypot(bx - ax, by - ay)
def angle_to(ax, ay, bx, by):  return math.atan2(by - ay, bx - ax)

# Pre-baked glow cache  {(r, col): Surface}
_glow_cache: dict = {}

def glow(surf, color, pos, radius, layers=3):
    key = (radius, color)
    if key not in _glow_cache:
        sz = radius * 2 + layers * 12 + 4
        s  = pygame.Surface((sz, sz), pygame.SRCALPHA)
        cx = sz // 2
        for i in range(layers, 0, -1):
            alpha = int(55 / i)
            r2    = radius + i * 5
            pygame.draw.circle(s, (*color, alpha), (cx, cx), r2)
        pygame.draw.circle(s, color, (cx, cx), radius)
        _glow_cache[key] = s
    g = _glow_cache[key]
    hw = g.get_width() // 2
    surf.blit(g, (int(pos[0]) - hw, int(pos[1]) - hw))

def text_glow(surf, txt, font, color, cx, cy):
    """Render text with a soft shadow glow."""
    shadow = font.render(txt, True, tuple(min(255, c // 2) for c in color))
    main   = font.render(txt, True, color)
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            surf.blit(shadow, (cx - main.get_width()//2 + dx,
                               cy - main.get_height()//2 + dy))
    surf.blit(main, (cx - main.get_width()//2, cy - main.get_height()//2))

# ══════════════════════════════════════════
#  SCREEN SHAKE
# ══════════════════════════════════════════
_shake = [0.0, 0.0]   # [timer, magnitude]

def shake(mag=8, dur=0.15):
    _shake[0] = max(_shake[0], dur)
    _shake[1] = max(_shake[1], mag)

def _shake_off():
    if _shake[0] <= 0:
        return (0, 0)
    m = _shake[1] * (_shake[0] / 0.15)
    return (random.randint(-int(m), int(m)), random.randint(-int(m), int(m)))

# ══════════════════════════════════════════
#  PARTICLES
# ══════════════════════════════════════════
_parts: list = []

class Particle:
    __slots__ = ('x','y','vx','vy','col','life','maxl','sz')
    def __init__(self, x, y, col, vx=0, vy=0, life=0.6, sz=3.0):
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = float(vx), float(vy)
        self.col = col
        self.life = self.maxl = life
        self.sz = float(sz)

    def update(self, dt):
        self.x  += self.vx * dt
        self.y  += self.vy * dt
        self.vx *= 0.90;  self.vy *= 0.90
        self.vy += 18 * dt      # soft gravity
        self.sz  = max(0.0, self.sz * 0.975)
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        a = max(0, self.life / self.maxl)
        r = max(1, int(self.sz))
        s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.col, int(a * 210)), (r+1, r+1), r)
        surf.blit(s, (int(self.x) - r - 1, int(self.y) - r - 1))

def _burst(x, y, col, n=20, spd=200, life=0.7, sz=4.0):
    for _ in range(n):
        a = random.uniform(0, math.pi * 2)
        s = random.uniform(spd * 0.3, spd)
        _parts.append(Particle(x, y, col,
            math.cos(a)*s, math.sin(a)*s - spd*0.15,
            random.uniform(life*0.5, life),
            random.uniform(sz*0.5, sz)))

def _sparks(x, y, col, n=8, spd=120):
    _burst(x, y, col, n, spd, life=0.35, sz=2.5)

# ══════════════════════════════════════════
#  BULLET
# ══════════════════════════════════════════
class Bullet:
    def __init__(self, x, y, angle, speed, dmg, col, sz=5, is_player=True):
        self.x, self.y = float(x), float(y)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.dmg = dmg;  self.col = col;  self.sz = sz
        self.is_player = is_player
        self.alive = True
        self.trail: list = []

    def update(self, dt):
        self.trail.append((int(self.x), int(self.y)))
        if len(self.trail) > 7: self.trail.pop(0)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if not in_room(self.x, self.y, margin=2):
            self.alive = False
            _sparks(self.x, self.y, self.col, 5, 80)

    def draw(self, surf):
        for i, (tx, ty) in enumerate(self.trail):
            frac = (i + 1) / len(self.trail)
            r = max(1, int(self.sz * frac * 0.55))
            s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.col, int(frac * 90)), (r+1, r+1), r)
            surf.blit(s, (tx - r - 1, ty - r - 1))
        glow(surf, self.col, (int(self.x), int(self.y)), self.sz, 2)

# ══════════════════════════════════════════
#  PLAYER
# ══════════════════════════════════════════
class Player:
    def __init__(self):
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0
        self.angle = 0.0
        self.hp = self.max_hp = 5
        self.speed       = 310.0
        self.dmg         = 1
        self.fire_rate   = 0.14
        self.fire_cd     = 0.0
        self.bullet_n    = 1
        self.spread      = 0.0
        self.dash_dur    = 0.0
        self.dash_cd     = 0.0
        self.invincible  = 0.0
        self.sz          = 13
        self.col         = CYAN
        self.score       = 0
        self.floor       = 1
        self.room_num    = 1
        self.kills       = 0
        self.respawn()

    def respawn(self):
        self.x, self.y = W // 2, H // 2
        self.vx = self.vy = 0.0

    def update(self, dt, bullets, enemies=None):
        keys   = pygame.key.get_pressed()
        mx, my = pygame.mouse.get_pos()

        # ── MOVE: Arrow keys OR WASD ──────────
        dx = dy = 0
        if keys[pygame.K_w] or keys[pygame.K_UP]:    dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:  dy += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:  dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]: dx += 1
        ln = math.hypot(dx, dy)
        if ln: dx /= ln; dy /= ln

        spd = 900 if self.dash_dur > 0 else self.speed
        self.x = clamp(self.x + dx * spd * dt, RX + self.sz + 4, RX + RW - self.sz - 4)
        self.y = clamp(self.y + dy * spd * dt, RY + self.sz + 4, RY + RH - self.sz - 4)

        # ── AIM: auto-aim at nearest enemy, OR mouse ──
        nearest = None
        nearest_d = 9999
        if enemies:
            for e in enemies:
                if e.alive:
                    d = dist(self.x, self.y, e.x, e.y)
                    if d < nearest_d:
                        nearest_d = d
                        nearest = e
        if nearest:
            self.angle = angle_to(self.x, self.y, nearest.x, nearest.y)
        else:
            self.angle = angle_to(self.x, self.y, mx, my)

        # timers
        self.fire_cd    = max(0.0, self.fire_cd    - dt)
        self.dash_cd    = max(0.0, self.dash_cd    - dt)
        self.dash_dur   = max(0.0, self.dash_dur   - dt)
        self.invincible = max(0.0, self.invincible - dt)

        # ── SHOOT: Z key, Enter, CTRL, or Left Mouse ──
        shooting = (keys[pygame.K_z] or keys[pygame.K_RETURN]
                    or keys[pygame.K_RCTRL] or keys[pygame.K_LCTRL]
                    or pygame.mouse.get_pressed()[0])
        if shooting and self.fire_cd <= 0:
            self._shoot(bullets)
            self.fire_cd = self.fire_rate

        # ── DASH: SPACE or SHIFT ──────────────
        dashing = keys[pygame.K_SPACE] or keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        if dashing and self.dash_cd <= 0 and (dx or dy):
            self.dash_dur   = 0.11
            self.dash_cd    = 0.60
            self.invincible = 0.14
            shake(3, 0.07)
            _sparks(self.x, self.y, self.col, 14, 180)

    def _shoot(self, bullets):
        for i in range(self.bullet_n):
            off = 0.0
            if self.bullet_n > 1:
                off = (i - (self.bullet_n - 1) / 2.0) * (self.spread or 0.20)
            a = self.angle + off + random.uniform(-0.03, 0.03)
            tip_x = self.x + math.cos(self.angle) * 22
            tip_y = self.y + math.sin(self.angle) * 22
            bullets.append(Bullet(tip_x, tip_y, a, 580, self.dmg,
                                  self.col, 5 + self.dmg, True))
        _sparks(self.x + math.cos(self.angle)*22,
                self.y + math.sin(self.angle)*22, self.col, 3, 70)

    def hit(self, dmg):
        if self.invincible > 0: return False
        self.hp -= dmg
        self.invincible = 0.75
        shake(12, 0.22)
        _burst(self.x, self.y, RED, 16, 160)
        return True

    def draw(self, surf):
        px, py = int(self.x), int(self.y)

        # dash trail
        if self.dash_dur > 0:
            for i in range(1, 5):
                ax = px - math.cos(self.angle) * i * 14
                ay = py - math.sin(self.angle) * i * 14
                glow(surf, CYAN, (int(ax), int(ay)), max(2, self.sz - i*2), 1)

        # glow halo
        glow(surf, self.col, (px, py), self.sz, 3)

        # ship triangle
        a  = self.angle
        pts = [
            (px + math.cos(a)          * self.sz * 1.5,
             py + math.sin(a)          * self.sz * 1.5),
            (px + math.cos(a + 2.45)   * self.sz * 0.75,
             py + math.sin(a + 2.45)   * self.sz * 0.75),
            (px + math.cos(a - 2.45)   * self.sz * 0.75,
             py + math.sin(a - 2.45)   * self.sz * 0.75),
        ]
        pygame.draw.polygon(surf, self.col,
                            [(int(p[0]), int(p[1])) for p in pts])

        # cockpit dot
        glow(surf, WHITE,
             (int(px + math.cos(a)*5), int(py + math.sin(a)*5)), 3, 1)

        # invincibility ring
        if self.invincible > 0 and int(self.invincible * 18) % 2 == 0:
            pygame.draw.circle(surf, WHITE, (px, py), self.sz + 5, 2)

        # dash-ready pip
        col = GREEN if self.dash_cd <= 0 else DARK
        pygame.draw.circle(surf, col, (px, py + self.sz + 10), 4)

        # aim ray
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.line(s, (*CYAN, 30), (px, py),
                         (int(px + math.cos(a)*90), int(py + math.sin(a)*90)), 1)
        surf.blit(s, (0, 0))

# ══════════════════════════════════════════
#  ENEMIES
# ══════════════════════════════════════════
_ETYPE = {
    'drone': dict(hp=2,  spd=(130,180), sz=12, col=TEAL,   dmg=1, val=10),
    'guard': dict(hp=5,  spd=( 80,110), sz=16, col=ORANGE, dmg=1, val=25),
    'tank':  dict(hp=14, spd=( 40, 60), sz=26, col=RED,    dmg=2, val=50),
    'ghost': dict(hp=3,  spd=(155,210), sz=14, col=PURPLE, dmg=1, val=35),
    'boss':  dict(hp=90, spd=(85, 85),  sz=44, col=PINK,   dmg=2, val=500),
}

class Enemy:
    def __init__(self, x, y, etype='drone'):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.alive = True
        self.etype = etype
        self.hit_flash = 0.0
        cfg = _ETYPE[etype]
        self.hp     = self.max_hp = cfg['hp']
        spd = cfg['spd']
        self.speed  = random.uniform(*spd)
        self.sz     = cfg['sz']
        self.col    = cfg['col']
        self.dmg    = cfg['dmg']
        self.val    = cfg['val']
        # type-specific extras
        self.shoot_cd   = random.uniform(1.0, 2.0)
        self.phase_cd   = random.uniform(1.5, 3.0)
        self.phased     = False
        self.spin       = 0.0
        self.boss_phase = 1
        self.charge_cd  = 0.0
        self.charge_dir = (0.0, 0.0)
        self.charging   = False

    # ── update ─────────────────────────
    def update(self, dt, px, py, bullets):
        if not self.alive: return
        self.hit_flash = max(0.0, self.hit_flash - dt)

        ax = px - self.x;  ay = py - self.y
        dl = math.hypot(ax, ay)
        if dl: ax /= dl;  ay /= dl

        if   self.etype == 'drone':  self._ai_drone(dt, ax, ay)
        elif self.etype == 'guard':  self._ai_guard(dt, ax, ay, dl, px, py, bullets)
        elif self.etype == 'tank':   self._ai_tank(dt, ax, ay, dl)
        elif self.etype == 'ghost':  self._ai_ghost(dt, ax, ay, px, py)
        elif self.etype == 'boss':   self._ai_boss(dt, ax, ay, dl, px, py, bullets)

        self.x = clamp(self.x + self.vx * dt, RX + self.sz + 3, RX + RW - self.sz - 3)
        self.y = clamp(self.y + self.vy * dt, RY + self.sz + 3, RY + RH - self.sz - 3)

    def _ai_drone(self, dt, ax, ay):
        self.vx = ax * self.speed
        self.vy = ay * self.speed

    def _ai_guard(self, dt, ax, ay, dl, px, py, bullets):
        target = 260
        if   dl > target + 30: self.vx = ax * self.speed;       self.vy = ay * self.speed
        elif dl < target - 30: self.vx = -ax * self.speed * .5; self.vy = -ay * self.speed * .5
        else:                  self.vx *= 0.80;                  self.vy *= 0.80

        self.shoot_cd -= dt
        if self.shoot_cd <= 0:
            self._fire(bullets, px, py, 210, 0.12)
            self.shoot_cd = random.uniform(1.2, 2.0)

    def _ai_tank(self, dt, ax, ay, dl):
        if self.charging:
            self.charge_cd -= dt
            self.vx = self.charge_dir[0] * self.speed * 3
            self.vy = self.charge_dir[1] * self.speed * 3
            if self.charge_cd <= 0: self.charging = False
        else:
            self.vx = ax * self.speed
            self.vy = ay * self.speed
            self.charge_cd -= dt
            if self.charge_cd <= 0 and dl < 180:
                self.charging  = True
                self.charge_cd = 0.55
                self.charge_dir = (ax, ay)
                shake(4, 0.08)

    def _ai_ghost(self, dt, ax, ay, px, py):
        self.phase_cd -= dt
        if self.phase_cd <= 0:
            self.phased = not self.phased
            self.phase_cd = random.uniform(1.2, 2.8)
            if not self.phased:           # reappear near player
                a2 = random.uniform(0, math.pi * 2)
                r2 = random.uniform(90, 160)
                self.x = clamp(px + math.cos(a2)*r2, RX+self.sz+10, RX+RW-self.sz-10)
                self.y = clamp(py + math.sin(a2)*r2, RY+self.sz+10, RY+RH-self.sz-10)
        if not self.phased:
            self.vx = ax * self.speed
            self.vy = ay * self.speed
        else:
            self.vx *= 0.6; self.vy *= 0.6

    def _ai_boss(self, dt, ax, ay, dl, px, py, bullets):
        # Transition to phase 2
        if self.hp <= self.max_hp // 2 and self.boss_phase == 1:
            self.boss_phase = 2
            self.speed = 125
            shake(18, 0.45)
            _burst(self.x, self.y, self.col, 50, 260)
            _burst(self.x, self.y, WHITE,    30, 200)

        self.spin += dt * (2.5 + (1 - self.hp/self.max_hp) * 4.5)

        # Orbit player
        orbit_a  = angle_to(px, py, self.x, self.y) + dt * 0.9
        target_x = px + math.cos(orbit_a) * 260
        target_y = py + math.sin(orbit_a) * 260
        tx = target_x - self.x;  ty = target_y - self.y
        tl = math.hypot(tx, ty)
        if tl > 0: self.vx = tx/tl * self.speed; self.vy = ty/tl * self.speed

        self.shoot_cd -= dt
        if self.shoot_cd <= 0:
            n_way = 8 if self.boss_phase == 2 else 4
            base  = angle_to(self.x, self.y, px, py)
            for i in range(n_way):
                a2 = base + i * (math.pi * 2 / n_way)
                bullets.append(Bullet(self.x, self.y, a2, 240, 1,
                                      self.col, 10, False))
            # extra homing shot in phase 2
            if self.boss_phase == 2:
                bullets.append(Bullet(self.x, self.y, base, 190, 2,
                                      WHITE, 9, False))
            self.shoot_cd = 0.60 if self.boss_phase == 2 else 1.05

    def _fire(self, bullets, px, py, spd, spread=0):
        a = angle_to(self.x, self.y, px, py) + random.uniform(-spread, spread)
        bullets.append(Bullet(self.x, self.y, a, spd, self.dmg, self.col, 8, False))

    # ── take damage ─────────────────────
    def hit(self, dmg):
        if self.etype == 'ghost' and self.phased: return False
        self.hp -= dmg
        self.hit_flash = 0.14
        _sparks(self.x, self.y, WHITE, 6, 110)
        if self.hp <= 0:
            self.alive = False
            _burst(self.x, self.y, self.col, 28, 260)
            if self.etype == 'boss':
                _burst(self.x, self.y, WHITE, 60, 320)
                shake(20, 0.55)
            else:
                shake(6, 0.13)
            return True
        return False

    # ── draw ────────────────────────────
    def draw(self, surf):
        if not self.alive: return
        px, py = int(self.x), int(self.y)
        col = WHITE if self.hit_flash > 0 else self.col

        if self.etype == 'ghost' and self.phased:
            s = pygame.Surface((self.sz*4+2, self.sz*4+2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.col, 45), (self.sz*2+1, self.sz*2+1), self.sz)
            surf.blit(s, (px - self.sz*2-1, py - self.sz*2-1))
            return

        if self.etype == 'boss':
            self._draw_boss(surf, col, px, py)
        else:
            self._draw_normal(surf, col, px, py)

    def _draw_normal(self, surf, col, px, py):
        glow(surf, col, (px, py), self.sz, 2)
        pygame.draw.circle(surf, DARK, (px, py), self.sz)
        pygame.draw.circle(surf, col,  (px, py), self.sz, 3)

        # shape per type
        if self.etype == 'drone':
            pygame.draw.circle(surf, col, (px, py), 6)
        elif self.etype == 'guard':
            for d in range(0, 360, 90):
                a2 = math.radians(d)
                pygame.draw.circle(surf, col,
                    (px + int(math.cos(a2)*8), py + int(math.sin(a2)*8)), 4)
        elif self.etype == 'tank':
            pygame.draw.rect(surf, col, (px-9, py-9, 18, 18), 3)
        elif self.etype == 'ghost':
            pygame.draw.circle(surf, col, (px, py), 6)
            pygame.draw.circle(surf, DARK, (px, py), 3)

        # hp bar (only if damaged)
        if self.hp < self.max_hp:
            bw = max(32, self.sz * 2 + 8)
            bx = px - bw//2;  by = py - self.sz - 13
            pygame.draw.rect(surf, DARK,     (bx, by, bw, 5))
            pygame.draw.rect(surf, self.col, (bx, by,
                int(bw * self.hp / self.max_hp), 5))

    def _draw_boss(self, surf, col, px, py):
        glow(surf, col, (px, py), self.sz, 4)

        # outer ring
        pygame.draw.circle(surf, DARK, (px, py), self.sz)
        pygame.draw.circle(surf, col,  (px, py), self.sz, 4)

        # spinning arms
        arm_n = 6 if self.boss_phase == 2 else 4
        for i in range(arm_n):
            a2 = self.spin + i * (math.pi * 2 / arm_n)
            ex = px + int(math.cos(a2) * self.sz)
            ey = py + int(math.sin(a2) * self.sz)
            ex2 = px + int(math.cos(a2) * (self.sz + 22))
            ey2 = py + int(math.sin(a2) * (self.sz + 22))
            glow(surf, col, (ex2, ey2), 8, 2)
            pygame.draw.line(surf, col, (ex, ey), (ex2, ey2), 3)

        # core
        core_col = WHITE if self.boss_phase == 2 else col
        glow(surf, core_col, (px, py), 12, 2)

        # big hp bar at top
        bw, bh = 460, 14
        bx = W//2 - bw//2;  by = RY - 35
        pygame.draw.rect(surf, DARK, (bx-3, by-3, bw+6, bh+6), border_radius=5)
        hp_w = int(bw * self.hp / self.max_hp)
        pygame.draw.rect(surf, col,  (bx, by, hp_w, bh), border_radius=3)
        phase_txt = "  ★ PHASE 2 ★" if self.boss_phase == 2 else ""
        bl = f_sm.render(f"BOSS  {self.hp} / {self.max_hp}{phase_txt}", True, col)
        surf.blit(bl, (W//2 - bl.get_width()//2, by - 22))

# ══════════════════════════════════════════
#  UPGRADES
# ══════════════════════════════════════════
UPGRADES = [
    {'name': 'RAPID FIRE',  'desc': 'Fire rate  ×0.62',    'col': CYAN,
     'fn': lambda p: setattr(p, 'fire_rate', p.fire_rate * 0.62)},
    {'name': 'POWER SHOT',  'desc': 'Damage  + 1',         'col': ORANGE,
     'fn': lambda p: setattr(p, 'dmg', p.dmg + 1)},
    {'name': 'TRIPLE SHOT', 'desc': 'Fire 3 bullets',      'col': GREEN,
     'fn': lambda p: setattr(p, 'bullet_n', min(p.bullet_n + 1, 5))},
    {'name': 'OVERDRIVE',   'desc': 'Move speed  ×1.22',   'col': PURPLE,
     'fn': lambda p: setattr(p, 'speed', p.speed * 1.22)},
    {'name': 'SHIELD CORE', 'desc': 'Max HP +2 & heal 2',  'col': GREEN,
     'fn': lambda p: (_apply_shield(p),)},
    {'name': 'WIDE SPREAD', 'desc': 'Spread  + 0.08 rad',  'col': CYAN,
     'fn': lambda p: setattr(p, 'spread', p.spread + 0.08)},
    {'name': 'DASH MASTER', 'desc': 'Dash cooldown  ×0.65','col': PURPLE,
     'fn': lambda p: None},           # handled specially below
    {'name': 'HEAVY ROUNDS','desc': 'Bullets are bigger',   'col': ORANGE,
     'fn': lambda p: setattr(p, 'dmg', p.dmg + 1)},
    {'name': 'LIFESTEAL',   'desc': 'Kill  → +0.5 HP',     'col': RED,
     'fn': lambda p: setattr(p, '_lifesteal', True)},
    {'name': 'BULLET STORM','desc': 'Fire 5 bullets',       'col': PINK,
     'fn': lambda p: setattr(p, 'bullet_n', 5)},
]

def _apply_shield(p):
    p.max_hp += 2
    p.hp = min(p.max_hp, p.hp + 2)

def _apply_upgrade(player, up):
    if up['name'] == 'DASH MASTER':
        # need a non-lambda for this one
        pass   # we'll handle via a flag on player
    up['fn'](player)

# ══════════════════════════════════════════
#  UPGRADE SCREEN
# ══════════════════════════════════════════
def upgrade_screen(player):
    pool    = [u for u in UPGRADES]
    choices = random.sample(pool, min(3, len(pool)))

    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:     pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                return   # skip
            if ev.type == pygame.MOUSEBUTTONDOWN:
                mx2, my2 = pygame.mouse.get_pos()
                for i, up in enumerate(choices):
                    card = pygame.Rect(W//2 - 500 + i*340, H//2 - 140, 290, 280)
                    if card.collidepoint(mx2, my2):
                        _apply_upgrade(player, up)
                        return

        # overlay
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 190))
        screen.blit(ov, (0, 0))

        text_glow(screen, "CHOOSE UPGRADE", f_big, GOLD, W//2, H//2 - 210)

        mx2, my2 = pygame.mouse.get_pos()
        for i, up in enumerate(choices):
            cx2  = W//2 - 360 + i * 350
            card = pygame.Rect(cx2 - 145, H//2 - 140, 290, 280)
            hov  = card.collidepoint(mx2, my2)

            # card bg
            bg = pygame.Surface((290, 280), pygame.SRCALPHA)
            pygame.draw.rect(bg, (*DARK, 220), (0,0,290,280), border_radius=14)
            pygame.draw.rect(bg, (*up['col'], 210 if hov else 90),
                             (0,0,290,280), 2, border_radius=14)
            screen.blit(bg, card.topleft)

            # icon
            glow(screen, up['col'], (cx2, H//2 - 55), 30 if hov else 22, 3)
            pygame.draw.circle(screen, up['col'], (cx2, H//2 - 55), 18 if hov else 14)

            # text
            ns = f_med.render(up['name'], True, WHITE if hov else up['col'])
            ds = f_sm.render(up['desc'], True, (190, 175, 210))
            screen.blit(ns, (cx2 - ns.get_width()//2, H//2 + 10))
            screen.blit(ds, (cx2 - ds.get_width()//2, H//2 + 55))
            if hov:
                hs = f_sm.render("CLICK TO CHOOSE", True, up['col'])
                screen.blit(hs, (cx2 - hs.get_width()//2, H//2 + 90))

        pygame.display.flip()
        clock.tick(60)

# ══════════════════════════════════════════
#  ROOM SPAWNER
# ══════════════════════════════════════════
def _rand_pos(margin=90):
    cx, cy = RX + RW//2, RY + RH//2
    for _ in range(200):
        x = random.randint(RX + margin, RX + RW - margin)
        y = random.randint(RY + margin, RY + RH - margin)
        if dist(x, y, cx, cy) > 130:
            return x, y
    return cx + random.choice([-200, 200]), cy + random.choice([-150, 150])

def spawn_enemies(floor_n, room_n):
    cx, cy = RX + RW//2, RY + RH//2
    enemies = []

    if room_n % 5 == 0:          # boss room
        enemies.append(Enemy(cx, RY + 160, 'boss'))
        return enemies

    diff = floor_n * 2 + room_n // 2

    # drones
    for _ in range(min(3 + diff, 12)):
        enemies.append(Enemy(*_rand_pos(), 'drone'))

    # guards from diff ≥ 2
    if diff >= 2:
        for _ in range(min(1 + diff // 3, 6)):
            enemies.append(Enemy(*_rand_pos(), 'guard'))

    # tanks from diff ≥ 4
    if diff >= 4:
        for _ in range(min(diff // 4, 4)):
            enemies.append(Enemy(*_rand_pos(), 'tank'))

    # ghosts from diff ≥ 5
    if diff >= 5:
        for _ in range(min(diff // 4, 4)):
            enemies.append(Enemy(*_rand_pos(), 'ghost'))

    return enemies

# ══════════════════════════════════════════
#  DRAW DUNGEON ROOM
# ══════════════════════════════════════════
_stars = [(random.randint(0, W), random.randint(0, H),
           random.uniform(0.2, 0.9)) for _ in range(80)]

def draw_room(surf):
    surf.fill(BG)

    # distant stars
    for sx2, sy2, sa in _stars:
        if random.random() < 0.002: continue
        r2 = max(1, int(sa * 2))
        pygame.draw.circle(surf, (int(sa*80), int(sa*60), int(sa*140)), (sx2, sy2), r2)

    # floor
    pygame.draw.rect(surf, (8, 6, 20), (RX, RY, RW, RH))

    # grid
    for x in range(RX, RX + RW + 1, 44):
        pygame.draw.line(surf, GRID_C, (x, RY), (x, RY + RH), 1)
    for y in range(RY, RY + RH + 1, 44):
        pygame.draw.line(surf, GRID_C, (RX, y), (RX + RW, y), 1)

    # wall
    pygame.draw.rect(surf, WALL_C, (RX, RY, RW, RH), 4)
    pygame.draw.rect(surf, (50, 30, 100), (RX + 4, RY + 4, RW - 8, RH - 8), 1)

    # corner glows
    for cx2, cy2 in [(RX, RY), (RX+RW, RY), (RX, RY+RH), (RX+RW, RY+RH)]:
        glow(surf, (60, 35, 120), (cx2, cy2), 10, 2)

# ══════════════════════════════════════════
#  HUD
# ══════════════════════════════════════════
def draw_hud(surf, player, enemies):
    # HP hearts
    for i in range(player.max_hp):
        col2 = GREEN if i < player.hp else (30, 22, 50)
        glow(surf, col2, (32 + i * 30, 38), 10, 2)
        pygame.draw.circle(surf, col2, (32 + i * 30, 38), 10)

    hp_l = f_sm.render("HP", True, (80, 255, 130))
    surf.blit(hp_l, (24, 55))

    # Score + floor
    sc = f_med.render(f"SCORE  {player.score:07d}", True, GOLD)
    surf.blit(sc, (W//2 - sc.get_width()//2, 8))

    fr = f_sm.render(f"FLOOR {player.floor}   ROOM {player.room_num}", True, (110, 90, 160))
    surf.blit(fr, (W//2 - fr.get_width()//2, 38))

    # Enemy counter
    n_alive = sum(1 for e in enemies if e.alive)
    if n_alive:
        ec = f_sm.render(f"ENEMIES  {n_alive}", True, (160, 60, 80))
        surf.blit(ec, (W - ec.get_width() - 20, 8))

    # Controls reminder bottom-right
    ctrl_hint = f_sm.render("ARROWS/WASD  Move   Z/ENTER  Shoot   SPACE  Dash", True, (80, 65, 115))
    surf.blit(ctrl_hint, (W//2 - ctrl_hint.get_width()//2, H - 26))

    # Kills
    kl = f_sm.render(f"Kills  {player.kills}", True, (80, 70, 110))
    surf.blit(kl, (W - kl.get_width() - 20, 30))

# ══════════════════════════════════════════
#  TITLE SCREEN
# ══════════════════════════════════════════
def title_screen():
    t = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        t += dt
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN): return

        screen.fill(BG)

        # animated grid
        for x in range(0, W, 60):
            a = int(30 + 18 * math.sin(t * 0.9 + x * 0.015))
            s = pygame.Surface((1, H), pygame.SRCALPHA)
            pygame.draw.line(s, (30, 18, 70, a), (0,0), (0, H))
            screen.blit(s, (x, 0))
        for y in range(0, H, 60):
            a = int(30 + 18 * math.sin(t * 0.9 + y * 0.015))
            s = pygame.Surface((W, 1), pygame.SRCALPHA)
            pygame.draw.line(s, (30, 18, 70, a), (0,0), (W, 0))
            screen.blit(s, (0, y))

        # ambient particles
        if random.random() < 0.35:
            _parts.append(Particle(
                random.randint(0, W), random.randint(0, H),
                random.choice([CYAN, PINK, PURPLE, GREEN, ORANGE]),
                vx=random.uniform(-25, 25), vy=random.uniform(-40, -5),
                life=random.uniform(1.5, 3.5), sz=random.uniform(1, 3)))
        for p in _parts[:]:
            if not p.update(dt): _parts.remove(p)
            else: p.draw(screen)

        pulse = 0.9 + 0.1 * math.sin(t * 2.8)
        glow(screen, CYAN, (W//2, H//2 - 90), int(90 * pulse), 3)

        text_glow(screen, "VOID  REAPER", f_huge, CYAN, W//2, H//2 - 95)
        text_glow(screen, "NEON  DUNGEON  ROGUELIKE", f_med, PINK, W//2, H//2 - 10)

        blink_col = (int(120 + 130*abs(math.sin(t*2))),
                     int(180 + 70*abs(math.sin(t*2))),
                     int(120 + 130*abs(math.sin(t*2))))
        text_glow(screen, "PRESS  ANY  KEY  TO  START", f_med, blink_col, W//2, H//2 + 65)

        ctrl = [
            ("Arrow Keys / WASD", "Move"),
            ("Z  or  ENTER",      "Shoot  (auto-aims!)"),
            ("SPACE  or  SHIFT",  "Dash  (invincible!)"),
            ("Mouse + LMB",       "Also works"),
        ]
        for i, (k, v) in enumerate(ctrl):
            ks = f_sm.render(k, True, GOLD)
            vs = f_sm.render(f"  —  {v}", True, (130, 110, 170))
            tx = W//2
            ty = H//2 + 128 + i * 30
            row = ks.get_width() + vs.get_width()
            screen.blit(ks, (tx - row//2, ty))
            screen.blit(vs, (tx - row//2 + ks.get_width(), ty))

        pygame.display.flip()

# ══════════════════════════════════════════
#  END SCREEN
# ══════════════════════════════════════════
def end_screen(player, won):
    t = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        t += dt
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN): return

        screen.fill(BG)
        col2 = GOLD if won else RED
        glow(screen, col2, (W//2, H//2 - 55), 160, 3)

        text_glow(screen, "YOU  WIN! ★" if won else "GAME  OVER", f_big, col2, W//2, H//2 - 120)
        text_glow(screen, f"Score:  {player.score:,}", f_med, WHITE, W//2, H//2 - 35)
        text_glow(screen, f"Floor {player.floor}  ·  Room {player.room_num}", f_med,
                  (160, 140, 200), W//2, H//2 + 15)
        text_glow(screen, f"Enemies defeated:  {player.kills}", f_sm,
                  (110, 100, 150), W//2, H//2 + 60)

        blink = (int(120 + 130*abs(math.sin(t*2))),)*3
        text_glow(screen, "PRESS  ANY  KEY", f_med, blink, W//2, H//2 + 120)

        pygame.display.flip()

# ══════════════════════════════════════════
#  MAIN GAME LOOP
# ══════════════════════════════════════════
def game_loop():
    global _shake

    player   = Player()
    bullets: list = []
    enemies: list = spawn_enemies(1, 1)
    _parts.clear()

    clear_cd   = 0.0    # countdown after room cleared
    room_clear = False

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        _shake[0] = max(0.0, _shake[0] - dt)

        # ── events ──────────────────────
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:    pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: return

        # ── update ──────────────────────
        if player.hp > 0:
            player.update(dt, bullets, enemies)

        # bullets
        for b in bullets[:]:
            b.update(dt)
            if not b.alive:
                bullets.remove(b);  continue
            px, py = player.x, player.y
            if b.is_player:
                for e in enemies:
                    if e.alive and dist(b.x, b.y, e.x, e.y) < e.sz + b.sz:
                        killed = e.hit(b.dmg)
                        if killed:
                            player.score += e.val
                            player.kills += 1
                            if getattr(player, '_lifesteal', False):
                                player.hp = min(player.max_hp, player.hp + 1)
                        b.alive = False
                        break
            else:
                if player.hp > 0 and dist(b.x, b.y, px, py) < player.sz + b.sz:
                    player.hit(b.dmg)
                    b.alive = False

        # enemies
        for e in enemies:
            if not e.alive: continue
            e.update(dt, player.x, player.y, bullets)
            if player.hp > 0 and dist(e.x, e.y, player.x, player.y) < e.sz + player.sz:
                player.hit(e.dmg)

        # particles
        for p in _parts[:]:
            if not p.update(dt): _parts.remove(p)

        # ── room clear logic ────────────
        alive = [e for e in enemies if e.alive]
        if not alive and not room_clear and enemies:
            room_clear = True
            clear_cd   = 2.2
            shake(7, 0.20)

        if room_clear:
            clear_cd -= dt
            if clear_cd <= 0:
                room_clear = False
                player.room_num += 1

                # upgrade every 2 rooms
                if player.room_num % 2 == 0:
                    upgrade_screen(player)
                    player.respawn()

                # new floor every 10 rooms
                if player.room_num > 10:
                    player.room_num  = 1
                    player.floor    += 1

                enemies = spawn_enemies(player.floor, player.room_num)
                bullets.clear()
                player.respawn()

        # ── game over ───────────────────
        if player.hp <= 0:
            _burst(player.x, player.y, CYAN, 60, 320)
            shake(22, 0.55)
            pygame.time.wait(1000)
            end_screen(player, False)
            return

        # ── draw ────────────────────────
        buf = pygame.Surface((W, H))
        draw_room(buf)

        for p in _parts:    p.draw(buf)
        for e in enemies:   e.draw(buf)
        if player.hp > 0:   player.draw(buf)
        for b in bullets:   b.draw(buf)
        draw_hud(buf, player, enemies)

        # room-clear flash
        if room_clear:
            pct = 1 - clear_cd / 2.2
            flash_col = (int(pct*255), 255, int(pct*80))
            text_glow(buf, "ROOM  CLEAR!", f_big, flash_col, W//2, H//2)
            # door glow on right wall
            door_s = pygame.Surface((50, 90), pygame.SRCALPHA)
            pygame.draw.rect(door_s, (*flash_col, 100), (0, 0, 50, 90), border_radius=6)
            buf.blit(door_s, (RX + RW - 52, RY + RH//2 - 45))

        off = _shake_off()
        screen.blit(buf, off)
        pygame.display.flip()

# ══════════════════════════════════════════
#  ENTRY
# ══════════════════════════════════════════
def main():
    while True:
        _parts.clear()
        _glow_cache.clear()
        title_screen()
        game_loop()

if __name__ == '__main__':
    main()
