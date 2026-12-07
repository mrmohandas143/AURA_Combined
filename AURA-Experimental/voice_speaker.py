# -*- coding: utf-8 -*-
"""Shared Male Voice TTS & Windows/Linux audio playback for AURA."""

import asyncio
import ctypes
import os
import subprocess
import tempfile
import time
import wave
import sys

EDGE_VOICE_TAMIL_MALE = "ta-IN-ValluvarNeural"
EDGE_VOICE_ENGLISH_MALE = "en-IN-PrabhatNeural"

MALE_VOICE_KEYWORDS = ("george", "david", "mark", "ravi", "prabhat", "valluvar", "male")
FEMALE_VOICE_KEYWORDS = ("zira", "hazel", "susan", "heera", "female")


def is_tamil_text(text: str) -> bool:
    """Return True if text contains any Tamil Unicode character (U+0B80..U+0BFF)."""
    return any("\u0B80" <= ch <= "\u0BFF" for ch in text)


class MaleVoiceSpeaker:
    """Handles text-to-speech using male voices for Tamil and English.

    1. Edge-TTS neural male voice (Valluvar for Tamil, Prabhat for English).
    2. Optional Gemini audio TTS fallback (when supported by the API key/model).
    3. Offline Windows OneCore/SAPI5 male voice (e.g. Microsoft George) or pyttsx3.
    """

    def __init__(self, client=None, tts_models=None, male_voice_name="Puck"):
        self.client = client
        self.tts_models = tts_models or []
        self.male_voice_name = male_voice_name
        self.sapi_voice = None
        self.sapi_token = None
        self.offline_engine = None
        self._init_offline_male_voice()

    def _init_offline_male_voice(self):
        """Initialize an offline male voice, preferring Windows OneCore male voices."""
        if sys.platform == "win32":
            try:
                import comtypes
                import comtypes.client

                comtypes.CoInitialize()
                sp = comtypes.client.CreateObject("SAPI.SpVoice")
                for reg_path in (
                    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices",
                    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices",
                ):
                    try:
                        cat = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory")
                        cat.SetId(reg_path, False)
                        tokens = cat.EnumerateTokens()
                        for i in range(tokens.Count):
                            tok = tokens.Item(i)
                            desc = tok.GetDescription().lower()
                            if any(m in desc for m in MALE_VOICE_KEYWORDS) and not any(
                                f in desc for f in FEMALE_VOICE_KEYWORDS
                            ):
                                self.sapi_voice = sp
                                self.sapi_token = tok
                                self.sapi_voice.Voice = tok
                                self.sapi_voice.Rate = -1
                                self.sapi_voice.Volume = 100
                                return
                    except Exception:
                        continue
            except Exception:
                pass

        try:
            import pyttsx3

            eng = pyttsx3.init()
            eng.setProperty("rate", 145)
            eng.setProperty("volume", 1.0)
            voices = eng.getProperty("voices") or []
            for v in voices:
                v_name = v.name.lower()
                if any(m in v_name for m in MALE_VOICE_KEYWORDS):
                    eng.setProperty("voice", v.id)
                    break
            else:
                for v in voices:
                    gender = (getattr(v, "gender", "") or "").lower()
                    if not any(f in v.name.lower() for f in FEMALE_VOICE_KEYWORDS) and "female" not in gender:
                        eng.setProperty("voice", v.id)
                        break
            self.offline_engine = eng
        except Exception:
            self.offline_engine = None

    def _play_wav_sounddevice(self, filepath: str) -> bool:
        """Play a WAV file directly through the active sounddevice output endpoint."""
        try:
            import numpy as np
            import sounddevice as sd

            with wave.open(filepath, "rb") as wf:
                sr = wf.getframerate()
                channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                frames = wf.readframes(wf.getnframes())

            if sampwidth == 2:
                audio = np.frombuffer(frames, dtype=np.int16)
            elif sampwidth == 1:
                audio = ((np.frombuffer(frames, dtype=np.uint8).astype(np.int16) - 128) << 8)
            else:
                return False

            if channels > 1:
                audio = audio.reshape(-1, channels)

            sd.play(audio, sr)
            sd.wait()
            return True
        except Exception:
            return False

    def _play_windows_mediaplayer(self, filepath: str) -> bool:
        """Play MP3/WAV via PresentationCore MediaPlayer (modern Windows WASAPI audio)."""
        ps_script = (
            "Add-Type -AssemblyName PresentationCore; "
            "$p = New-Object System.Windows.Media.MediaPlayer; "
            "$p.Volume = 1.0; "
            "$p.Open([Uri]$env:AURA_AUDIO_PATH); "
            "$t0 = Get-Date; "
            "while (-not $p.NaturalDuration.HasTimeSpan -and ((Get-Date) - $t0).TotalSeconds -lt 5) { "
            "Start-Sleep -Milliseconds 30 }; "
            "if (-not $p.NaturalDuration.HasTimeSpan) { $p.Close(); exit 2 }; "
            "$dur = $p.NaturalDuration.TimeSpan.TotalSeconds; "
            "$p.Play(); "
            "$start = Get-Date; "
            "while ($p.Position.TotalSeconds -lt ($dur - 0.05) -and ((Get-Date) - $start).TotalSeconds -lt ($dur + 3)) { "
            "Start-Sleep -Milliseconds 50 }; "
            "Start-Sleep -Milliseconds 120; "
            "$p.Close()"
        )
        try:
            env = os.environ.copy()
            env["AURA_AUDIO_PATH"] = os.path.abspath(filepath)
            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            return res.returncode == 0
        except Exception:
            return False

    def _play_windows_mci(self, filepath: str) -> bool:
        """Fallback MP3/WAV playback via Windows MCI with explicit quoting and max volume."""
        alias = f"aura_{int(time.time() * 1000)}"
        short_path = filepath
        try:
            buf = ctypes.create_unicode_buffer(512)
            if ctypes.windll.kernel32.GetShortPathNameW(filepath, buf, 512):
                short_path = buf.value or filepath
        except Exception:
            pass

        try:
            if filepath.lower().endswith(".mp3"):
                open_cmd = f'open "{short_path}" type mpegvideo alias {alias}'
            else:
                open_cmd = f'open "{short_path}" alias {alias}'

            r_open = ctypes.windll.winmm.mciSendStringW(open_cmd, None, 0, None)
            if r_open == 0:
                ctypes.windll.winmm.mciSendStringW(f"setaudio {alias} volume to 1000", None, 0, None)
                r_play = ctypes.windll.winmm.mciSendStringW(f"play {alias} wait", None, 0, None)
                ctypes.windll.winmm.mciSendStringW(f"close {alias}", None, 0, None)
                return r_play == 0
            ctypes.windll.winmm.mciSendStringW(f"close {alias}", None, 0, None)
        except Exception:
            pass
        return False

    def _play_wav_or_mp3(self, filepath: str) -> bool:
        """Play a WAV or MP3 audio file across Windows and Linux/Raspberry Pi."""
        if not filepath or not os.path.exists(filepath):
            return False

        if sys.platform == "win32":
            if filepath.lower().endswith(".wav"):
                if self._play_wav_sounddevice(filepath):
                    return True
                try:
                    import winsound

                    winsound.PlaySound(filepath, winsound.SND_FILENAME)
                    return True
                except Exception:
                    pass

            if self._play_windows_mediaplayer(filepath):
                return True

            if self._play_windows_mci(filepath):
                return True

            return False

        for cmd in (
            f'mpg123 -q "{filepath}" 2>/dev/null',
            f'aplay -q "{filepath}" 2>/dev/null',
            f'ffplay -nodisp -autoexit -loglevel quiet "{filepath}" 2>/dev/null',
        ):
            if os.system(cmd) == 0:
                return True
        return False

    def _speak_edge_male(self, text: str, is_tamil: bool) -> bool:
        """Speak in authentic neural male voice (Tamil: Valluvar, English: Prabhat)."""
        temp_mp3 = os.path.join(tempfile.gettempdir(), f"aura_male_{int(time.time() * 1000)}.mp3")
        try:
            import edge_tts

            voice = EDGE_VOICE_TAMIL_MALE if is_tamil else EDGE_VOICE_ENGLISH_MALE

            async def _run():
                comm = edge_tts.Communicate(text=text, voice=voice)
                await comm.save(temp_mp3)

            asyncio.run(_run())

            if os.path.exists(temp_mp3) and os.path.getsize(temp_mp3) > 0:
                played = self._play_wav_or_mp3(temp_mp3)
                if not played:
                    print("⚠️ [Audio Warning]: Speech was generated, but audio playback failed.")
                return played
        except Exception as e:
            ver = getattr(sys.modules.get("edge_tts"), "__version__", "unknown")
            print(f"⚠️ [Voice Warning]: Edge-TTS ({ver}) male voice failed ({e}). Trying fallback...")
            if "403" in str(e):
                print("   💡 Tip: Run 'python -m pip install --upgrade \"edge-tts>=7.3.1\"' or use '.\\.venv\\Scripts\\python.exe aura.py'.")
        finally:
            try:
                if os.path.exists(temp_mp3):
                    os.remove(temp_mp3)
            except Exception:
                pass
        return False

    def _speak_gemini_male(self, clean_text: str) -> bool:
        """Optional Gemini audio TTS fallback when configured models support AUDIO output."""
        if not self.client or not self.tts_models:
            return False
        from google.genai import types

        for tts_model in self.tts_models:
            temp_wav = os.path.join(tempfile.gettempdir(), f"aura_male_{int(time.time() * 1000)}.wav")
            try:
                response = self.client.models.generate_content(
                    model=tts_model,
                    contents=clean_text,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                    voice_name=self.male_voice_name
                                )
                            )
                        ),
                    ),
                )
                pcm_data = None
                if response.candidates and response.candidates[0].content:
                    for part in response.candidates[0].content.parts:
                        if part.inline_data and part.inline_data.data:
                            pcm_data = part.inline_data.data
                            break
                if pcm_data:
                    with wave.open(temp_wav, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(24000)
                        wf.writeframes(pcm_data)
                    return self._play_wav_or_mp3(temp_wav)
            except Exception:
                continue
            finally:
                try:
                    if os.path.exists(temp_wav):
                        os.remove(temp_wav)
                except Exception:
                    pass
        return False

    def _speak_offline_male(self, clean_text: str, is_tamil: bool) -> bool:
        """Speak using offline Windows OneCore male voice (George) or pyttsx3."""
        if is_tamil:
            print("⚠️ [Audio Warning]: Offline fallback cannot speak Tamil script without Edge-TTS.")
            return False

        if self.sapi_voice and self.sapi_token:
            try:
                import comtypes

                comtypes.CoInitialize()
                self.sapi_voice.Voice = self.sapi_token
                self.sapi_voice.Speak(clean_text)
                return True
            except Exception as e:
                print(f"⚠️ [Voice Warning]: Offline SAPI male voice failed ({e}).")

        if self.offline_engine:
            try:
                self.offline_engine.say(clean_text)
                self.offline_engine.runAndWait()
                return True
            except Exception as e:
                print(f"⚠️ [Voice Warning]: Offline pyttsx3 voice failed ({e}).")
        return False

    def speak(self, text: str, forced_lang: str = None):
        """Print and speak the answer aloud in a gentle male voice."""
        if not text or not text.strip():
            return

        clean_text = text.strip()
        print(f"\n🤖 [AURA (Male Voice)]: {clean_text}\n")

        has_tamil = is_tamil_text(clean_text)
        has_latin = any("a" <= ch.lower() <= "z" for ch in clean_text)
        is_tamil = has_tamil or (forced_lang == "ta" and not has_latin)

        if self._speak_edge_male(clean_text, is_tamil):
            return

        if self._speak_gemini_male(clean_text):
            return

        if not self._speak_offline_male(clean_text, is_tamil):
            print("❌ [Audio Error]: Unable to play voice output. Check speaker & internet connection.")
