"""
attendance/aura_bridge.py
=========================
Non-blocking HTTP/JSON event emitter that forwards Campus Monitor recognition
and entry events to the concurrently running AURA voice assistant.

Uses a background daemon thread and a bounded queue so the OpenCV camera loop
never stalls waiting on network I/O or AURA's speech pipeline.
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class AuraEventBridge:
    """Asynchronously emits recognition events to AURA's local HTTP bridge."""

    def __init__(
        self,
        endpoint_url: Optional[str] = "http://127.0.0.1:8765/event",
        cooldown_seconds: float = 45.0,
        timeout_seconds: float = 1.5,
    ) -> None:
        self.endpoint_url = (endpoint_url or "").strip()
        self.enabled = bool(self.endpoint_url)
        self.cooldown_seconds = cooldown_seconds
        self.timeout_seconds = timeout_seconds

        self._queue: queue.Queue[Optional[Dict]] = queue.Queue(maxsize=64)
        self._last_sent: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None

        if self.enabled:
            self._worker = threading.Thread(
                target=self._run_worker,
                name="AuraEventBridge",
                daemon=True,
            )
            self._worker.start()
            logger.info("AuraEventBridge started -> %s", self.endpoint_url)

    def emit_recognition(self, res: Dict) -> bool:
        """
        Queue a recognition result for AURA if it is a matched person and
        either an entry/re-entry was logged or the per-person cooldown elapsed.
        """
        if not self.enabled or not res.get("matched"):
            return False

        person_key = str(res.get("reg_no") or res.get("person_id") or res.get("name"))
        logged = bool(res.get("logged"))
        reason = res.get("log_reason", "")
        reason_l = reason.lower()

        # Determine event status
        if logged:
            status = "re-entry" if "re-entered" in reason_l else "entry"
        elif "out-time" in reason_l:
            status = "exit"
        else:
            status = "inside"

        # Only notify AURA on entry/re-entry, or first sighting if already inside
        # Respect cooldown so we don't spam AURA on every camera frame
        now = time.monotonic()
        with self._lock:
            last = self._last_sent.get(person_key)
            if not logged and last is not None and (now - last) < self.cooldown_seconds:
                return False
            # Even when logged=True, guard against rapid duplicate sends within 5s
            if last is not None and (now - last) < 5.0:
                return False
            self._last_sent[person_key] = now

        payload = {
            "event": "person_recognized",
            "person_id": res.get("person_id"),
            "name": res.get("name", ""),
            "reg_no": res.get("reg_no", ""),
            "role": res.get("role", ""),
            "info": res.get("info", ""),
            "confidence": round(float(res.get("confidence", 0.0)), 4),
            "logged": logged,
            "log_reason": reason,
            "status": status,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        try:
            self._queue.put_nowait(payload)
            return True
        except queue.Full:
            logger.warning("AuraEventBridge queue full; dropping event for %s", res.get("name"))
            return False

    def _run_worker(self) -> None:
        while not self._stop_event.is_set():
            try:
                payload = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if payload is None:
                self._queue.task_done()
                break

            try:
                body = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    self.endpoint_url,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    resp.read()
            except urllib.error.URLError as exc:
                logger.debug("AURA bridge unreachable (%s): %s", self.endpoint_url, exc)
            except Exception as exc:
                logger.debug("AURA bridge send error: %s", exc)
            finally:
                self._queue.task_done()

    def close(self) -> None:
        if not self.enabled:
            return
        self._stop_event.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=1.5)
