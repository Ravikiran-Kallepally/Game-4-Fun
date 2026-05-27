const express = require('express');
const http    = require('http');
const { Server } = require('socket.io');
const path    = require('path');

const app    = express();
const server = http.createServer(app);
const io     = new Server(server, {
  cors: { origin: '*' },
  maxHttpBufferSize: 2e7
});
app.use(express.static(path.join(__dirname, 'public')));

// ══════════════════════════════════════════
//  PRINCESS QUEST  —  Game Constants
// ══════════════════════════════════════════
const GW = 800, GH = 800, CX = 400, CY = 400;
const WALL = 55;          // wall thickness
const PR   = 34;          // player radius
const GR   = 26;          // guard  radius
const DRAG_R = 50;        // princess interact radius
const SPEED  = 0.80;
const FRIC   = 0.855;
const MAX_LIVES = 3;

// Rescue: fill at RATE/frame when touching, drain at DRAIN when not
const RESCUE_RATE  = 0.5;   // ~200 frames = ~6.5s uninterrupted
const RESCUE_DRAIN = 0.28;
const RESCUE_WIN   = 100;

// Guards
const GUARD_CONFIGS = [
  // inner ring (CCW)
  { r: 115, a: 0,            spd:  0.018, col: '#b01010' },
  { r: 115, a: Math.PI*2/3,  spd:  0.018, col: '#b01010' },
  { r: 115, a: Math.PI*4/3,  spd:  0.018, col: '#b01010' },
  // outer ring (CW)
  { r: 195, a: Math.PI/3,    spd: -0.013, col: '#7a0808' },
  { r: 195, a: Math.PI,      spd: -0.013, col: '#7a0808' },
  { r: 195, a: Math.PI*5/3,  spd: -0.013, col: '#7a0808' },
];
const DETECT_R   = 150;   // player detection range
const G_SPD_PAT  = 1.9;   // patrol speed
const G_SPD_CHS  = 3.4;   // chase speed
const STUN_TIME  = 55;    // frames stunned after being hit
const G_RESPAWN  = 8000;  // ms to respawn

const COLORS = ['#ff6b6b','#4d96ff','#6bcb77','#ffd93d'];
const EMOJIS = ['😤','😎','🤪','😈'];

// ══════════════════════════════════════════
//  ROOM HELPERS
// ══════════════════════════════════════════
const rooms = new Map();

function code4() {
  const s = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  return Array.from({length:4}, ()=>s[Math.floor(Math.random()*s.length)]).join('');
}

function makeGuards() {
  return GUARD_CONFIGS.map((cfg, i) => ({
    id: i,
    x: CX + Math.cos(cfg.a) * cfg.r,
    y: CY + Math.sin(cfg.a) * cfg.r,
    vx: 0, vy: 0,
    patrolAngle: cfg.a,
    patrolR: cfg.r,
    patrolSpd: cfg.spd,
    state: 'patrol',
    health: 3, maxHealth: 3,
    alive: true,
    stunTimer: 0,
    col: cfg.col,
  }));
}

function makePad(x, y) { return Math.max(WALL+PR+4, Math.min(GW-WALL-PR-4, x)); }

function makePlayer(id, name, color, emoji, faceDataUrl, idx) {
  const pad = WALL + PR + 12;
  const corners = [
    [pad, pad], [GW-pad, pad],
    [pad, GH-pad], [GW-pad, GH-pad],
  ];
  const [sx, sy] = corners[idx % 4];
  return {
    id, name, color, emoji, faceDataUrl,
    x: sx, y: sy, sx, sy,
    vx: 0, vy: 0,
    inputX: 0, inputY: 0,
    lives: MAX_LIVES, alive: true,
    rescueProgress: 0,
    hitFlash: 0, wobble: 0,
    bob: Math.random() * Math.PI * 2,
    idx,
  };
}

// ══════════════════════════════════════════
//  GAME TICK  (runs at ~30fps per room)
// ══════════════════════════════════════════
function tick(room) {
  if (room.state !== 'playing') return;

  const alive = [...room.players.values()].filter(p => p.alive);

  // ── 1. Move players ────────────────────
  alive.forEach(p => {
    p.vx += p.inputX * SPEED;
    p.vy += p.inputY * SPEED;
    const spd = Math.hypot(p.vx, p.vy);
    if (spd > 13) { p.vx = p.vx/spd*13; p.vy = p.vy/spd*13; }
    p.vx *= FRIC; p.vy *= FRIC;
    p.x  += p.vx; p.y  += p.vy;
    p.hitFlash = Math.max(0, p.hitFlash - 0.04);
    p.wobble  *= 0.88;

    // Wall bounce
    if (p.x < WALL+PR)      { p.x = WALL+PR;      p.vx =  Math.abs(p.vx)*0.55; }
    if (p.x > GW-WALL-PR)   { p.x = GW-WALL-PR;   p.vx = -Math.abs(p.vx)*0.55; }
    if (p.y < WALL+PR)      { p.y = WALL+PR;       p.vy =  Math.abs(p.vy)*0.55; }
    if (p.y > GH-WALL-PR)   { p.y = GH-WALL-PR;   p.vy = -Math.abs(p.vy)*0.55; }

    // ── Rescue progress ──
    const dist = Math.hypot(p.x - CX, p.y - CY);
    if (dist < PR + DRAG_R) {
      p.rescueProgress = Math.min(RESCUE_WIN, p.rescueProgress + RESCUE_RATE);
      if (p.rescueProgress >= RESCUE_WIN) {
        room.state = 'gameover';
        clearInterval(room.loop);
        io.to(room.code).emit('game-over', {
          winnerId:    p.id,
          winnerName:  p.name,
          winnerColor: p.color,
          winnerEmoji: p.emoji,
          winnerFace:  p.faceDataUrl,
        });
        return;
      }
    } else {
      p.rescueProgress = Math.max(0, p.rescueProgress - RESCUE_DRAIN);
    }
  });

  // ── 2. Player–player collisions ────────
  for (let i = 0; i < alive.length; i++) {
    for (let j = i+1; j < alive.length; j++) {
      const a = alive[i], b = alive[j];
      const dx = b.x-a.x, dy = b.y-a.y;
      const d  = Math.hypot(dx, dy);
      if (d < PR*2 && d > 0.01) {
        const nx = dx/d, ny = dy/d;
        const rv = (a.vx-b.vx)*nx + (a.vy-b.vy)*ny;
        if (rv > 0) {
          const imp = rv * 0.84;
          a.vx -= imp*nx; a.vy -= imp*ny;
          b.vx += imp*nx; b.vy += imp*ny;
        }
        const ov = (PR*2 - d)*0.55;
        a.x -= nx*ov; a.y -= ny*ov;
        b.x += nx*ov; b.y += ny*ov;
        const f = Math.hypot(a.vx-b.vx, a.vy-b.vy);
        a.hitFlash = b.hitFlash = Math.min(1, f*0.14);
        a.wobble   = b.wobble   = Math.min(1, f*0.11);
        // Bump penalty to rescue (players fight over princess!)
        if (Math.hypot((a.x+b.x)/2-CX, (a.y+b.y)/2-CY) < 120) {
          a.rescueProgress = Math.max(0, a.rescueProgress - 8);
          b.rescueProgress = Math.max(0, b.rescueProgress - 8);
        }
      }
    }
  }

  // ── 3. Guard AI + collisions ───────────
  room.guards.forEach(g => {
    if (!g.alive) return;
    if (g.stunTimer > 0) {
      g.stunTimer--;
      g.vx *= 0.78; g.vy *= 0.78;
      g.x  += g.vx; g.y  += g.vy;
      // bounds
      g.x = Math.max(WALL+GR, Math.min(GW-WALL-GR, g.x));
      g.y = Math.max(WALL+GR, Math.min(GH-WALL-GR, g.y));
      return;
    }

    // Find nearest alive player
    let nearest = null, nearDist = 9999;
    alive.forEach(p => {
      const d = Math.hypot(p.x-g.x, p.y-g.y);
      if (d < nearDist) { nearDist = d; nearest = p; }
    });

    if (nearest && nearDist < DETECT_R) {
      g.state = 'chase';
      const dx = nearest.x-g.x, dy = nearest.y-g.y;
      const l  = Math.hypot(dx, dy);
      if (l > 0) {
        g.vx += dx/l * 0.45; g.vy += dy/l * 0.45;
        const s = Math.hypot(g.vx, g.vy);
        if (s > G_SPD_CHS) { g.vx = g.vx/s*G_SPD_CHS; g.vy = g.vy/s*G_SPD_CHS; }
      }
    } else {
      g.state = 'patrol';
      g.patrolAngle += g.patrolSpd;
      const tx = CX + Math.cos(g.patrolAngle) * g.patrolR;
      const ty = CY + Math.sin(g.patrolAngle) * g.patrolR;
      const dx = tx-g.x, dy = ty-g.y, l = Math.hypot(dx, dy);
      if (l > 2) {
        g.vx += dx/l*0.28; g.vy += dy/l*0.28;
        const s = Math.hypot(g.vx, g.vy);
        if (s > G_SPD_PAT) { g.vx = g.vx/s*G_SPD_PAT; g.vy = g.vy/s*G_SPD_PAT; }
      }
    }
    g.vx *= 0.88; g.vy *= 0.88;
    g.x  += g.vx; g.y  += g.vy;
    g.x = Math.max(WALL+GR, Math.min(GW-WALL-GR, g.x));
    g.y = Math.max(WALL+GR, Math.min(GH-WALL-GR, g.y));

    // Guard ↔ player collision
    alive.forEach(p => {
      const dx = p.x-g.x, dy = p.y-g.y;
      const d  = Math.hypot(dx, dy);
      if (d < PR+GR) {
        const pSpd = Math.hypot(p.vx, p.vy);
        const nx = dx/d, ny = dy/d;
        if (pSpd > 5) {
          // Player charges guard — deals damage!
          g.health--;
          g.stunTimer = STUN_TIME;
          g.vx = nx*11; g.vy = ny*11;
          p.vx = -nx*3.5; p.vy = -ny*3.5;
          p.hitFlash = 0.6;
          if (g.health <= 0) {
            g.alive = false;
            const cfg = GUARD_CONFIGS[g.id];
            setTimeout(() => {
              if (rooms.has(room.code) && room.state === 'playing') {
                g.health = g.maxHealth; g.alive = true; g.stunTimer = 0;
                g.x = CX + Math.cos(cfg.a)*cfg.r;
                g.y = CY + Math.sin(cfg.a)*cfg.r;
                g.vx = 0; g.vy = 0;
                io.to(room.code).emit('guard-spawn', { id: g.id, x: g.x, y: g.y });
              }
            }, G_RESPAWN);
          }
        } else {
          // Guard bashes player back — lose rescue progress!
          p.x = g.x + nx*(PR+GR+2);
          p.y = g.y + ny*(PR+GR+2);
          p.vx = nx*8;  p.vy = ny*8;
          p.hitFlash = 1; p.wobble = 1;
          p.rescueProgress = Math.max(0, p.rescueProgress - 18);
        }
      }
    });
  });

  // ── 4. Broadcast ───────────────────────
  const ps = [...room.players.values()].map(p => ({
    id: p.id,
    x: p.x, y: p.y,
    alive: p.alive,
    hitFlash: p.hitFlash, wobble: p.wobble,
    rescueProgress: p.rescueProgress,
  }));
  const gs = room.guards.map(g => ({
    id: g.id, x: g.x, y: g.y,
    alive: g.alive, health: g.health,
    state: g.state, stunTimer: g.stunTimer,
  }));
  io.to(room.code).emit('tick', { players: ps, guards: gs });
}

// ══════════════════════════════════════════
//  SOCKET HANDLERS
// ══════════════════════════════════════════
io.on('connection', socket => {

  socket.on('create-room', () => {
    let code; do { code = code4(); } while (rooms.has(code));
    rooms.set(code, {
      code, hostId: socket.id,
      players: new Map(),
      guards:  makeGuards(),
      state: 'lobby',
      loop: null,
    });
    socket.join(code);
    socket.emit('room-created', { code });
  });

  socket.on('join-room', ({ code }) => {
    code = (code||'').toUpperCase().trim();
    const room = rooms.get(code);
    if (!room)                  return socket.emit('join-err','Room not found 🤷');
    if (room.players.size >= 4) return socket.emit('join-err','Room is full (4/4) 😅');
    if (room.state !== 'lobby') return socket.emit('join-err','Quest already started! ⚔️');
    socket.join(code);
    const existing = [...room.players.values()].map(p =>
      ({ id:p.id, name:p.name, color:p.color, emoji:p.emoji, faceDataUrl:p.faceDataUrl, idx:p.idx }));
    socket.emit('room-joined', { code, existing, count: room.players.size });
  });

  socket.on('player-setup', ({ code, name, faceDataUrl }) => {
    const room = rooms.get(code);
    if (!room) return;
    const idx   = room.players.size;
    const color = COLORS[idx], emoji = EMOJIS[idx];
    const p = makePlayer(socket.id, (name||'Hero').substring(0,12), color, emoji, faceDataUrl, idx);
    room.players.set(socket.id, p);
    io.to(code).emit('player-joined', {
      id: socket.id, name: p.name, color, emoji, faceDataUrl, idx,
      count: room.players.size,
    });
  });

  socket.on('start-game', ({ code }) => {
    const room = rooms.get(code);
    if (!room || socket.id !== room.hostId) return;
    if (room.players.size < 2) return socket.emit('join-err','Need at least 2 heroes! ⚔️');
    room.guards = makeGuards(); // fresh guards
    room.state  = 'countdown';
    io.to(code).emit('countdown');
    setTimeout(() => {
      room.state = 'playing';
      io.to(code).emit('game-start', {
        players: [...room.players.values()].map(p => ({
          id:p.id, name:p.name, color:p.color, emoji:p.emoji,
          faceDataUrl:p.faceDataUrl, idx:p.idx,
          x:p.x, y:p.y, sx:p.sx, sy:p.sy, bob:p.bob, lives:p.lives, alive:p.alive,
        })),
        guards: room.guards.map(g => ({ id:g.id, x:g.x, y:g.y, health:g.health, alive:g.alive })),
      });
      room.loop = setInterval(() => tick(room), 33);
    }, 4400);
  });

  socket.on('input', ({ code, x, y }) => {
    const room = rooms.get(code);
    if (!room) return;
    const p = room.players.get(socket.id);
    if (p && p.alive) { p.inputX = x; p.inputY = y; }
  });

  socket.on('disconnect', () => {
    rooms.forEach((room, code) => {
      if (!room.players.has(socket.id)) return;
      const p = room.players.get(socket.id);
      room.players.delete(socket.id);
      io.to(code).emit('player-left', { id: socket.id, name: p.name, count: room.players.size });
      if (room.players.size === 0) {
        clearInterval(room.loop); rooms.delete(code);
      } else if (socket.id === room.hostId) {
        room.hostId = room.players.keys().next().value;
        io.to(code).emit('new-host', { id: room.hostId });
      }
    });
  });
});

const PORT = process.env.PORT || 3000;
server.listen(PORT, () =>
  console.log(`\n👸 PRINCESS QUEST server → http://localhost:${PORT}\n`));
