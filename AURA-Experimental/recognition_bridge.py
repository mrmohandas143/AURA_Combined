# -*- coding: utf-8 -*-
"""
AURA Recognition Bridge & Personalized Greeter
==============================================
Runs a lightweight local HTTP/JSON server concurrently with AURA's voice loop
to receive face-recognition and entry events from Campus Monitor, and greets
recognized people aloud using their role and stored data.
"""

from __future__ import annotations

import json
import os
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Dict, List, Optional


PROFILES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "person_profiles.json")


def _load_extra_profiles() -> Dict[str, Dict]:
    """Load optional extra person profiles from person_profiles.json if present."""
    if not os.path.exists(PROFILES_FILE):
        return {}
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _find_matching_memories(name: str, role: str, memories: List[str]) -> List[str]:
    """Find memory facts in robot_memory.json / CORE_LAB_FACTS relevant to this person."""
    if not memories:
        return []
    tokens = [t.lower() for t in name.replace(".", " ").split() if len(t) >= 3]
    # Handle common name variations like "Mohan D Das" -> "mohandas"
    joined = "".join(t.lower() for t in name.replace(".", " ").split())
    if len(joined) >= 4:
        tokens.append(joined)
    if role and len(role.strip()) >= 3:
        tokens.append(role.strip().lower())

    matched = []
    for fact in memories:
        fact_l = fact.lower()
        if any(tok in fact_l for tok in tokens):
            matched.append(fact)
    return matched[:4]


class PersonGreeter:
    """Processes Campus Monitor recognition events and speaks tailored greetings."""

    def __init__(
        self,
        speaker,
        memory_mgr,
        client=None,
        primary_model: str = "gemini-2.5-flash",
        fallback_model: str = "gemini-2.0-flash",
        speak_lock: Optional[threading.Lock] = None,
        is_speaking_event: Optional[threading.Event] = None,
        greeting_cooldown: float = 60.0,
        default_lang: str = "en",
    ) -> None:
        self.speaker = speaker
        self.memory_mgr = memory_mgr
        self.client = client
        self.primary_model = primary_model
        self.fallback_model = fallback_model
        self.speak_lock = speak_lock or threading.Lock()
        self.is_speaking_event = is_speaking_event or threading.Event()
        self.greeting_cooldown = greeting_cooldown
        self.default_lang = default_lang

        self._last_greeted: Dict[str, float] = {}
        self._recent_visitors: List[Dict] = []
        self._state_lock = threading.Lock()

    def get_recent_visitors_context(self) -> str:
        """Return a short summary of recently recognized visitors for Gemini context."""
        with self._state_lock:
            if not self._recent_visitors:
                return ""
            lines = []
            for v in self._recent_visitors[-10:]:
                role_part = f" ({v['role']})" if v.get("role") else ""
                lines.append(f"- {v['name']}{role_part} [{v['status']}] at {v['timestamp']}")
            return "\nRECENTLY RECOGNIZED VISITORS AT CAMERA:\n" + "\n".join(lines) + "\n"

    def _enrich_person(self, event: Dict) -> Dict:
        name = (event.get("name") or "").strip()
        reg_no = (event.get("reg_no") or "").strip()
        role = (event.get("role") or "").strip()
        info = (event.get("info") or "").strip()

        profiles = _load_extra_profiles()
        prof = profiles.get(reg_no) or profiles.get(name) or {}
        if not role and prof.get("role"):
            role = str(prof["role"]).strip()
        if not info and prof.get("info"):
            info = str(prof["info"]).strip()

        memories = self.memory_mgr.get_all_memories() if self.memory_mgr else []
        matched_memories = _find_matching_memories(name, role, memories)

        return {
            "name": name,
            "reg_no": reg_no,
            "role": role,
            "info": info,
            "memories": matched_memories,
            "status": event.get("status", "entry"),
            "logged": bool(event.get("logged", False)),
            "timestamp": event.get("timestamp", ""),
        }

    def _build_fallback_greeting(self, p: Dict) -> str:
        name = p["name"] or "Guest"
        role = p["role"]
        info = p["info"]
        role_l = role.lower()

        if any(k in role_l for k in ("principal", "director", "chairman", "secretary", "dean", "hod", "official")):
            role_phrase = f", our respected {role}," if role else ""
            extra = f" {info}" if info else ""
            return (
                f"Warmest welcome, {name}{role_phrase} to the iGrid Lab! "
                f"Your entry has been registered.{extra} It is an honor to have you here."
            ).strip()

        if any(k in role_l for k in ("developer", "creator", "engineer", "architect")):
            role_phrase = f", my {role}" if role else ""
            return (
                f"Welcome back, {name}{role_phrase}! "
                f"Your entry has been registered at the iGrid Lab. Great to see you!"
            )

        if role:
            return (
                f"Hello {name}, welcome to the iGrid Lab! "
                f"Your entry as {role} has been registered."
            )

        return f"Hello {name}, welcome to the iGrid Lab! Your entry has been registered."

    def _generate_greeting(self, p: Dict) -> str:
        if not self.client:
            return self._build_fallback_greeting(p)

        mem_text = "\n".join(f"- {m}" for m in p["memories"]) if p["memories"] else "None"
        prompt = (
            "You are AURA, a warm, intelligent humanoid robot at the iGrid Lab.\n"
            "The Campus Monitor camera just recognized a person and registered their entry.\n"
            "Generate a concise, natural spoken greeting (1 to 2 sentences max) in English "
            "using their name, role, and the data provided about them.\n"
            "Rules:\n"
            "- If their role is a higher official (e.g. Principal, Director, Chairman, Secretary, HOD, Vice Principal), "
            "be extra respectful and welcoming.\n"
            "- If their role is a Developer / Creator, greet them warmly and appreciate their work on AURA / iGrid Lab.\n"
            "- Mention that their entry is registered.\n"
            "- Keep it natural for spoken text-to-speech (no markdown, no emojis, no bullet points).\n\n"
            f"Name: {p['name']}\n"
            f"Reg No: {p['reg_no']}\n"
            f"Role: {p['role'] or 'Not specified'}\n"
            f"Profile Info: {p['info'] or 'None'}\n"
            f"Related Lab Memory Facts:\n{mem_text}\n"
            f"Event Status: {p['status']}\n"
        )

        for model_name in (self.primary_model, self.fallback_model):
            try:
                resp = self.client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                if resp and resp.text:
                    return resp.text.strip().replace("*", "")
            except Exception:
                continue

        return self._build_fallback_greeting(p)

    def handle_event(self, event: Dict) -> None:
        """Process a single recognition event from Campus Monitor."""
        if event.get("event") != "person_recognized":
            return

        enriched = self._enrich_person(event)
        name = enriched["name"]
        if not name or name.lower() == "unknown":
            return

        with self._state_lock:
            self._recent_visitors.append({
                "name": name,
                "reg_no": enriched["reg_no"],
                "role": enriched["role"],
                "status": enriched["status"],
                "timestamp": enriched["timestamp"],
            })
            if len(self._recent_visitors) > 30:
                self._recent_visitors = self._recent_visitors[-30:]

        # Do not speak a welcome greeting on exit events
        if enriched["status"] == "exit":
            print(f"\n📷 [Campus Monitor -> AURA]: {name} exited ({enriched['timestamp']}).")
            return

        key = enriched["reg_no"] or name
        now = time.monotonic()
        with self._state_lock:
            last = self._last_greeted.get(key)
            if last is not None and (now - last) < self.greeting_cooldown:
                return
            self._last_greeted[key] = now

        role_display = f" [{enriched['role']}]" if enriched["role"] else ""
        print(
            f"\n📷 [Campus Monitor -> AURA]: Recognized {name}{role_display} "
            f"({enriched['status']}) — preparing greeting..."
        )

        greeting = self._generate_greeting(enriched)

        with self.speak_lock:
            self.is_speaking_event.set()
            try:
                self.speaker.speak(greeting, forced_lang=self.default_lang)
            finally:
                self.is_speaking_event.clear()


class RecognitionBridgeServer:
    """Background HTTP server that receives events from Campus Monitor."""

    def __init__(
        self,
        greeter: PersonGreeter,
        host: str = "127.0.0.1",
        port: int = 8765,
    ) -> None:
        self.greeter = greeter
        self.host = host
        self.port = port
        self._queue: queue.Queue[Optional[Dict]] = queue.Queue(maxsize=64)
        self._stop_event = threading.Event()
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._server_thread: Optional[threading.Thread] = None
        self._worker_thread: Optional[threading.Thread] = None

    def start(self) -> None:
        event_queue = self._queue

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return  # Keep AURA console clean

            def _send_json(self, code: int, obj: Dict) -> None:
                body = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/health":
                    self._send_json(200, {"status": "ok"})
                else:
                    self._send_json(404, {"error": "not found"})

            def do_POST(self):
                if self.path != "/event":
                    self._send_json(404, {"error": "not found"})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length) if length > 0 else b"{}"
                    payload = json.loads(raw.decode("utf-8"))
                    event_queue.put_nowait(payload)
                    self._send_json(200, {"queued": True})
                except queue.Full:
                    self._send_json(503, {"error": "queue full"})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})

        self._httpd = ThreadingHTTPServer((self.host, self.port), _Handler)
        self._server_thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="AuraBridgeHTTP",
            daemon=True,
        )
        self._worker_thread = threading.Thread(
            target=self._process_events,
            name="AuraBridgeWorker",
            daemon=True,
        )
        self._server_thread.start()
        self._worker_thread.start()
        print(f"🔗 [AURA Bridge]: Listening for Campus Monitor on http://{self.host}:{self.port}/event")

    def _process_events(self) -> None:
        while not self._stop_event.is_set():
            try:
                event = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if event is None:
                self._queue.task_done()
                break
            try:
                self.greeter.handle_event(event)
            except Exception as exc:
                print(f"⚠️ [AURA Bridge Error]: {exc}")
            finally:
                self._queue.task_done()

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
