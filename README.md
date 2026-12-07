# Combined System: Campus Monitor + AURA Voice Assistant

This workspace integrates **Campus Monitor** (real-time face recognition & attendance logging) with **AURA** (bilingual Tamil/English humanoid robot voice assistant) so both run **concurrently** and share live recognition events.

When a registered person (such as a **Developer**, **Principal**, or **Higher Official**) appears in front of the camera:
1. **Campus Monitor** recognizes their face, logs their entry/exit in `attendance.db`, and sends a non-blocking JSON event to AURA.
2. **AURA** enriches the event with the person's `role`, `info`, [person_profiles.json](AURA-Experimental/person_profiles.json), and `robot_memory.json`, then speaks a personalized greeting while continuing to listen for voice commands.

---

## Architecture

```text
+-----------------------------------+        HTTP POST /event         +-----------------------------------+
|  Campus_Monitor-Experimental      |  -----------------------------> |  AURA-Experimental                |
|  (venv)                           |     http://127.0.0.1:8765       |  (.venv)                          |
|                                   |                                 |                                   |
|  - cli/main.py monitor            |  {name, reg_no, role, info,     |  - recognition_bridge.py          |
|  - attendance/engine.py           |   status, logged, timestamp}    |    (ThreadingHTTPServer +         |
|  - attendance/aura_bridge.py      |                                 |     PersonGreeter)                |
|  - data/attendance.db             |                                 |  - aura.py / aura_text_mode.py    |
+-----------------------------------+                                 +-----------------------------------+
```

- **Concurrent & Non-Blocking:** Each project runs in its own Python virtual environment (`venv` / `.venv`) as an independent process. Campus Monitor sends events from a background thread so camera FPS never drops.
- **Audio Coordination:** AURA uses a shared `speak_lock` and `is_speaking_event` so camera-triggered greetings and voice-chat responses never talk over each other, and microphone capture pauses while AURA is speaking.
- **Microphone Support:** `VoiceListener` in `aura.py` uses PyAudio when available and automatically falls back to `sounddevice` + `numpy` on Windows/Python 3.14.

---

## Project Structure

- [run_concurrent.py](run_concurrent.py) — Single-command launcher that starts AURA and Campus Monitor concurrently.
- [commands.txt](commands.txt) — Quick-reference command cheat sheet.
- **Campus Monitor (`Campus_Monitor-Experimental/`):**
  - [cli/main.py](Campus_Monitor-Experimental/cli/main.py) — CLI (`register`, `set-profile`, `monitor`, `list`, `report`, `export`, `export-alerts`).
  - [attendance/engine.py](Campus_Monitor-Experimental/attendance/engine.py) — Face detection, embedding, recognition, and attendance pipeline.
  - [attendance/aura_bridge.py](Campus_Monitor-Experimental/attendance/aura_bridge.py) — Background HTTP/JSON event emitter (`AuraEventBridge`).
  - [db/schema.py](Campus_Monitor-Experimental/db/schema.py) & [db/crud.py](Campus_Monitor-Experimental/db/crud.py) — SQLite database (`persons` includes `role` and `info`).
- **AURA (`AURA-Experimental/`):**
  - [aura.py](AURA-Experimental/aura.py) — Voice-to-voice assistant (Tamil, Tanglish, English) with `sounddevice` mic fallback.
  - [aura_text_mode.py](AURA-Experimental/aura_text_mode.py) — Text-input mode with spoken male voice output.
  - [recognition_bridge.py](AURA-Experimental/recognition_bridge.py) — `RecognitionBridgeServer` and `PersonGreeter`.
  - [person_profiles.json](AURA-Experimental/person_profiles.json) — Optional extra role/info overrides by `reg_no` or `name`.
  - [memory_manager.py](AURA-Experimental/memory_manager.py) & [robot_memory.json](AURA-Experimental/robot_memory.json) — Persistent lab knowledge and user-taught memories.

---

## Prerequisites

1. **API Key:** Ensure `AURA-Experimental/.env` contains a valid Gemini API key:
   ```env
   GOOGLE_API_KEY=your_api_key_here
   ```
2. **Hardware:** Working webcam (for Campus Monitor) and microphone/speakers (for AURA voice mode).

---

## Quick Start (Concurrent Mode)

Run from `e:\Combined`:

```powershell
# Standard Voice Mode (Camera Monitor + AURA Voice-to-Voice)
.\AURA-Experimental\.venv\Scripts\python.exe run_concurrent.py --camera 0

# Text Mode (Camera Monitor + AURA Text Input with Spoken Voice)
.\AURA-Experimental\.venv\Scripts\python.exe run_concurrent.py --camera 0 --text
```

Optional flags for `run_concurrent.py`:
- `--camera 0` — Camera index (default `0`).
- `--every 3` — Process every Nth frame (default `3`).
- `--port 8765` — Local bridge port (default `8765`).
- `--cooldown 60` — Minimum seconds before greeting the same person again (default `60`).
- `--cuda` — Enable CUDA backend in Campus Monitor (e.g., Jetson Nano).

Press `Q` / `ESC` in the camera window or `Ctrl+C` in the terminal to stop both processes cleanly.

---

## Managing Members, Roles & Info

### Register a New Person (with Role & Info)
```powershell
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py register --name "Dr. G. Balakrishnan" --reg-no "PRIN001" --role "Principal & Director" --info "Principal of IGCE and Director of Indra Ganesan Institutions"
```

### Update Role / Info for an Existing Person (No Camera Needed)
```powershell
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py set-profile --reg-no "811223243044" --role "Developer" --info "Software developer and tester at iGrid Lab"
```

### List Registered Members
```powershell
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py list
```

---

## Attendance Reports & Excel Exports

```powershell
# Today's attendance summary
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py report

# Export today's attendance to Excel
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py export

# Export unknown-person alerts to Excel
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py export-alerts
```

---

## Running Each Project Separately

```powershell
# Terminal 1: Start AURA with recognition bridge
.\AURA-Experimental\.venv\Scripts\python.exe AURA-Experimental\aura.py --bridge-port 8765

# Terminal 2: Start Campus Monitor pointing to AURA
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py monitor --camera 0 --aura-url http://127.0.0.1:8765/event
```

To run Campus Monitor without AURA:
```powershell
.\Campus_Monitor-Experimental\venv\Scripts\python.exe Campus_Monitor-Experimental\cli\main.py monitor --camera 0 --no-aura
```
