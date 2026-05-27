# 🎮 Fun With Claude — Game Collection

A collection of games built for fun with friends. Two completely different games live here:

---

## 🥊 Game 1 — Princess Quest (Web, Multiplayer)

> 4 players join from their own phones and compete to rescue the princess from the dungeon!

### How to Play
1. Host runs the server and shares the URL
2. Each friend opens the link on their phone
3. Everyone snaps a selfie or uploads a photo — your face becomes your hero
4. Host taps **RAID THE DUNGEON!**
5. Fight through guards, hold the princess for **5 seconds** to win!
6. Only ONE hero can save her 👸

### Game Mechanics
- 👺 **6 guards** patrol in 2 rings (inner = fast, outer = slow)
- ⚡ **Charge into guards** at speed to stun & defeat them
- 💛 **Rescue ring** fills around the princess in your colour as you hold her
- 💥 Guards knock you back and reset your rescue progress
- 👑 Crown appears above whoever is leading
- Guards **respawn** every ~8 seconds

### Run Locally (same WiFi)

```bash
npm install
npm start
```

Find your computer's local IP and share it:
```
http://YOUR_LOCAL_IP:3000
```
Friends open that on their phones. Find your IP with:
```powershell
ipconfig | findstr IPv4
```

### Deploy Online (free)

**Railway (easiest):**
1. Go to [railway.app](https://railway.app) → sign up free
2. **New Project** → **Deploy from GitHub repo** → pick this repo
3. **Settings** → **Domains** → **Generate Domain**
4. Share the URL — anyone anywhere can join!

**Render (alternative):**
1. Go to [render.com](https://render.com) → sign up free
2. **New** → **Web Service** → connect this repo
3. Build command: `npm install` · Start command: `npm start`

### Mobile Controls
| Action | Control |
|--------|---------|
| Move | Drag anywhere on screen (virtual joystick) |
| Desktop fallback | WASD or Arrow Keys |

### Web Game Files
| File | Purpose |
|------|---------|
| `server.js` | Node.js + Socket.io authoritative game server |
| `public/index.html` | Mobile-first multiplayer client |
| `face-rumble.html` | Original local 4-player sumo version (no server needed) |
| `package.json` | Node.js dependencies |

---

## ⚡ Game 2 — Void Reaper (Python, Single Player)

> Neon dungeon roguelike shooter. Clear rooms, fight bosses, collect upgrades.

### How to Play

**Install (one time only):**
```powershell
pip install pygame
```

**Start the game:**
```powershell
python void_reaper.py
```

### Controls
| Key | Action |
|-----|--------|
| `Arrow Keys` or `WASD` | Move |
| `Z` or `Enter` | Shoot (auto-aims at nearest enemy!) |
| `Space` or `Shift` | Dash — brief invincibility |
| `Mouse + Left Click` | Also works for aim & shoot |
| `ESC` | Quit to menu |

### Enemies
| Enemy | Colour | Behaviour |
|-------|--------|-----------|
| **Drone** | 🟦 Teal | Fast, beelines straight at you |
| **Guard** | 🟧 Orange | Keeps distance and shoots |
| **Tank** | 🟥 Red | Slow but **charges** when close |
| **Ghost** | 🟪 Purple | Phases out, teleports near you |
| **Boss** | 💜 Pink | 4-way bullets → 8-way burst at 50% HP |

### Upgrade System
Every 2 rooms cleared you pick 1 of 3 random upgrades:

| Upgrade | Effect |
|---------|--------|
| Rapid Fire | Fire rate ×0.62 |
| Power Shot | Damage +1 |
| Triple Shot | Fire 3 bullets at once |
| Bullet Storm | Fire 5 bullets at once |
| Overdrive | Move speed ×1.22 |
| Shield Core | Max HP +2 and heal 2 |
| Wide Spread | Wider bullet spread |
| Heavy Rounds | Bigger bullets |
| Lifesteal | Each kill restores 0.5 HP |
| Dash Master | Dash cooldown ×0.65 |

### Dungeon Structure
- 10 rooms per floor, boss every 5th room
- Difficulty scales with floor + room number
- New floor = harder enemies, more of them

### Python Game Files
| File | Purpose |
|------|---------|
| `void_reaper.py` | Complete game (single file) |
| `requirements_python.txt` | Python dependencies (just pygame) |

---

## 📁 Repo Structure

```
/
├── README.md                  ← This file
│
├── 🥊 Princess Quest (Web)
│   ├── server.js
│   ├── package.json
│   ├── public/
│   │   └── index.html
│   └── face-rumble.html       ← Local-only version, no server needed
│
└── ⚡ Void Reaper (Python)
    ├── void_reaper.py
    └── requirements_python.txt
```

---

## 🛠 Requirements

**Princess Quest** — Node.js 18+
```bash
npm install
npm start
```

**Void Reaper** — Python 3.10+
```bash
pip install pygame
python void_reaper.py
```
