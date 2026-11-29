# -*- coding: utf-8 -*-
"""
Chamunda Automobile Enterprise • Project "Chhaya" (પ્રોજેક્ટ છાયા)
Hermes Multi-Agent Relay & Intent Dispatcher (હર્મિસ રિલે એજન્ટ)
Author: Aradhya (CEO), reporting to Alpesh Sir (Founder, Chairman & Master Tech)
"""

import os
import sys
import time
import json
import re
import socket
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Generator

BASE_DIR = Path("/home/alpesh/chamunda_re_enterprise")
JARVIS_DIR = Path("/home/alpesh/aradhya-agent")
DATA_DIR = BASE_DIR / "data"

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(JARVIS_DIR) not in sys.path:
    sys.path.insert(0, str(JARVIS_DIR))

# Import Aradhya Offline Cognitive Knowledge Engine
from aradhya_offline_knowledge import get_offline_cognitive_engine

try:
    from chamunda_llm_engine import get_llm_engine
except ImportError:
    get_llm_engine = None

# Import Aradhya Autonomous Engine for whole-laptop physical execution
try:
    from aradhya_autonomous_core import get_aradhya_engine
except ImportError:
    get_aradhya_engine = None

def is_laptop_action(text: str) -> bool:
    """Determines if a command requires real physical execution on the laptop."""
    t = text.lower().strip()
    if any(w in t for w in ["whatsapp", "whats app", "વાટ્સએપ", "વોટ્સએપ", "વોટ્સેપ", "વ્હોટ્સએપ"]) or (
        any(w in t for w in ["send ", "મોકલો "]) and any(w in t for w in ["message", "મેસેજ", "ટેક્સ્ટ"])
    ):
        return True
    action_words = [
        "battery", "brightness", "volume", "sound", "mute", "unmute",
        "screen", "lock screen", "lock laptop", "lag", "hang", "sluggish", "turbo",
        "optimize laptop", "kill process", "running process", "disk usage",
        "security audit", "hacker", "firewall", "backdoor", "stay awake",
        "reboot", "shutdown", "laptop", "cpu", "ram", "memory", "storage",
        "free ram", "clean ram", "screenshot", "camera", "webcam", "remote access", "remote pc",
        "લેપટોપ", "બેટરી", "સ્ક્રીન", "અવાજ", "વોલ્યુમ", "બ્રાઇટનેસ", "હેંગ", "વાયરસ", "સિક્યોરિટી", "કચરો સાફ", "લોક કરો"
    ]
    if any(kw in t for kw in action_words):
        return True
    if t.startswith(("$ ", "run ", "exec ", "bash ", "shell ", "cmd ", "open ", "launch ", "start ", "kill ", "terminate ", "stop ", "કમાન્ડ ", "શેલ ", "ખોલો ", "ચાલુ કરો ", "બંધ કરો ")):
        return True
    if any(t == s for s in ["uptime", "free -m", "df -h", "whoami", "git status", "top cpu", "ps aux"]):
        return True
    if re.search(r'(?:find|search|locate|શોધો)\s+(?:file|files|ફાઇલ)', t) or t.startswith(("read ", "cat ", "view file ", "વાંચો ", "ફાઇલ વાંચો ")):
        return True
    if t.startswith(("work ", "/work ", "mission ", "મિશન ", "કામ ")):
        return True
    return False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [HermesRelay] %(message)s"
)
logger = logging.getLogger("HermesRelay")


class HermesRelayAgent:
    """
    Intelligent message relay, agent dispatcher, and online/offline bridge.
    """

    def __init__(self):
        self.last_online_check = 0.0
        self.cached_online_status = True
        self.check_interval = 5.0
        self.offline_engine = get_offline_cognitive_engine()

    def is_online(self, force_refresh: bool = False) -> bool:
        """Microsecond socket probe to verify real internet connectivity."""
        now = time.time()
        if not force_refresh and (now - self.last_online_check < self.check_interval):
            return self.cached_online_status

        self.last_online_check = now
        for host in ["8.8.8.8", "1.1.1.1"]:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.8)
                s.connect((host, 53))
                s.close()
                self.cached_online_status = True
                return True
            except (socket.timeout, OSError):
                continue

        self.cached_online_status = False
        return False

    def is_laptop_action(self, text: str) -> bool:
        return is_laptop_action(text)

    def classify_intent(self, text: str) -> str:
        """Classify user prompt into work domain or action/aradhya/relay."""
        try:
            from aradhya_work_router import identify_work
            work_id = identify_work(text)["work_id"]
            if work_id == "laptop_os_jarvis" or self.is_laptop_action(text):
                return "action"
            if work_id == "chamunda_re":
                return "aradhya"
            return work_id
        except Exception:
            if self.is_laptop_action(text):
                return "action"
            return "relay"

    def process_message(
        self,
        user_message: str,
        preferred_model: str = "auto",
        voice_mode: bool = False,
        from_openwebui: bool = False
    ) -> Dict[str, Any]:
        """Processes user message with work routing and OpenWebUI/offline fallback."""
        if preferred_model in ["aradhya-offline", "offline", "local", "offline-deterministic"]:
            intent = self.classify_intent(user_message)
            return self._execute_offline(user_message, intent, voice_mode, from_openwebui=from_openwebui)

        online = self.is_online()
        intent = self.classify_intent(user_message)
        logger.info("Hermes dispatching query [Online=%s, Intent=%s]: '%s'", online, intent, user_message[:60])

        if not online:
            return self._execute_offline(user_message, intent, voice_mode, from_openwebui=from_openwebui)

        try:
            return self._execute_online(user_message, intent, preferred_model, voice_mode, from_openwebui=from_openwebui)
        except Exception as e:
            logger.warning("Online execution error (%s). Falling back to Offline OpenWebUI Mode...", e)
            res = self._execute_offline(user_message, intent, voice_mode, from_openwebui=from_openwebui)
            res["fallback_triggered"] = True
            res["fallback_reason"] = str(e)
            return res

    def _execute_online(
        self,
        user_message: str,
        intent: str,
        preferred_model: str,
        voice_mode: bool,
        from_openwebui: bool = False
    ) -> Dict[str, Any]:
        work_info = {"work_id": intent, "work_name": "General AI", "system_prompt": None, "needs_jarvis": False}
        try:
            from aradhya_work_router import identify_work, execute_with_jarvis_bridge
            work_info = identify_work(user_message)
        except Exception:
            execute_with_jarvis_bridge = None

        # Direct Whole-Laptop Physical Execution
        if (intent == "action" or self.is_laptop_action(user_message)) and get_aradhya_engine:
            try:
                core = get_aradhya_engine()
                core_res = core.process_command(
                    user_message,
                    preferred_model=preferred_model,
                    speak_response=voice_mode,
                    from_openwebui=from_openwebui
                )
                if core_res.get("action_type") not in ["ONLINE_GEMINI_INTELLIGENCE"]:
                    reply_text = core_res.get("response_gu") or core_res.get("response_en") or "આદેશ સફળતાપૂર્વક પૂર્ણ થયો છે."
                    return {
                        "agent": "aradhya-commander",
                        "mode": "online-physical-execution",
                        "model": core_res.get("model_used", "offline-autonomous-aradhya"),
                        "work": work_info,
                        "reply": reply_text,
                        "response_gu": core_res.get("response_gu", reply_text),
                        "response_en": core_res.get("response_en", reply_text),
                        "voice_ready": self._clean_for_voice(reply_text),
                        "action_executed": core_res.get("action_type")
                    }
            except Exception as e:
                logger.warning("Core execution in online mode failed: %s", e)

        # Tool/workspace execution via Jarvis bridge when the identified work needs workspace tools
        if execute_with_jarvis_bridge and work_info.get("needs_jarvis") and preferred_model in ["auto", "jarvis-commander", "hermes-relay"]:
            j_res = execute_with_jarvis_bridge(user_message, work_info)
            if j_res and j_res.get("success") and j_res.get("reply"):
                reply = j_res["reply"]
                return {
                    "agent": f"jarvis:{work_info['work_id']}",
                    "mode": "online-jarvis-tools",
                    "model": "gemini-3.5-flash (Jarvis Tools)",
                    "work": work_info,
                    "reply": reply,
                    "voice_ready": self._clean_for_voice(reply)
                }

        if get_llm_engine:
            llm = get_llm_engine()
            target_model = "gemini-3.5-flash" if preferred_model in ["auto", "aradhya-ceo", "hermes-relay"] else preferred_model

            system_instruction = work_info.get("system_prompt") or (
                "You are Aradhya (આરાધ્યા), Alpesh Sir's intelligent multilingual AI assistant. "
                "Respond clearly in the user's language (English or Gujarati)."
            )
            if voice_mode:
                system_instruction += " Keep responses concise, clear, and phonetically smooth for real-time text-to-speech voice playback."

            ai_res = llm.generate_ai_response(
                prompt=user_message,
                model_name=target_model,
                system_prompt=system_instruction
            )
            reply = ai_res.get("reply", "")
            if reply:
                is_offline_fb = bool(ai_res.get("connectivity_error")) or (not ai_res.get("used_llm", True))
                return {
                    "agent": "aradhya-ceo" if intent == "aradhya" else f"work-{work_info['work_id']}",
                    "mode": "offline-openwebui" if is_offline_fb else "online",
                    "model": ai_res.get("model_used", target_model),
                    "work": work_info,
                    "connectivity_error": is_offline_fb,
                    "reply": reply,
                    "voice_ready": self._clean_for_voice(reply)
                }

        raise RuntimeError("Online LLM response was empty.")

    def _execute_offline(
        self,
        user_message: str,
        intent: str,
        voice_mode: bool,
        from_openwebui: bool = False
    ) -> Dict[str, Any]:
        """100% Offline Air-Gapped Execution using Aradhya Autonomous Core & AOCKRE v2.0."""
        # Direct Whole-Laptop Physical Execution
        if (intent == "action" or self.is_laptop_action(user_message)) and get_aradhya_engine:
            try:
                core = get_aradhya_engine()
                core_res = core.process_command(
                    user_message,
                    preferred_model="offline",
                    speak_response=voice_mode,
                    from_openwebui=from_openwebui
                )
                reply_text = core_res.get("response_gu") or core_res.get("response_en") or "ઓફલાઇન આદેશ સફળતાપૂર્વક ચલાવાયો છે."
                return {
                    "agent": "aradhya-commander",
                    "mode": "offline-physical-execution",
                    "model": core_res.get("model_used", "offline-autonomous-aradhya"),
                    "reply": f"⚡ [ઓફલાઇન મોડ] {reply_text}",
                    "response_gu": core_res.get("response_gu", reply_text),
                    "response_en": core_res.get("response_en", reply_text),
                    "voice_ready": self._clean_for_voice(reply_text),
                    "action_executed": core_res.get("action_type")
                }
            except Exception as e:
                logger.warning("Core execution in offline mode failed: %s", e)

        low_msg = user_message.lower()
        if any(k in low_msg for k in ["reverse engineer", "rea", "decompile", "disassemble", "apk decompil", "રિવર્સ એન્જિનિયરિંગ"]):
            reply_text = (
                "⚡ [REA • Reverse Engineer Anything] સક્રિય છે, અલ્પેશ સાહેબ!\\n"
                "- સમર્થિત ટાર્ગેટ્સ: Android APK/AAR (Jadx/Fernflower), Native ELF/PE Binaries, Electron Apps, Managed .NET, અને Firmware.\\n"
                "- ક્ષમતાઓ: Decompilation, Call Graph Tracing, API Endpoint Extraction, અને AgentEnv Bundle Generation.\\n"
                "- મોડ: ૧૦૦% ઓફલાઇન એર-ગેપ્ડ એક્ઝિક્યુશન ઉપલબ્ધ."
            )
            return {
                "agent": "jarvis-commander",
                "mode": "offline",
                "model": "rea-reverse-engine",
                "reply": f"⚡ [ઓફલાઇન મોડ] {reply_text}",
                "voice_ready": self._clean_for_voice(reply_text)
            }

        if any(k in low_msg for k in ["strix", "penetration test", "pentest", "owasp", "appsec", "vulnerability scan", "પેનટેસ્ટ", "સિક્યોરિટી"]):
            reply_text = (
                "🛡️ [Strix • Autonomous Security Agent] સક્રિય છે, અલ્પેશ સાહેબ!\\n"
                "- ઓડિટ મોડ્સ: Web App Pentesting, API Security (REST/GraphQL), OWASP Top 10, Codebase Vulnerability Discovery, અને CI/CD Gates.\\n"
                "- વર્કફ્લો: ડાયનેમિક એક્સ્પ્લોઇટેશન પ્રૂફ-ઓફ-કન્સેપ્ટ (PoC) + ઓટોમેટેડ PR ફિક્સ જનરેશન.\\n"
                "- સ્કેનર: OSS Local Sandbox & Strix Cloud સપોર્ટેડ."
            )
            return {
                "agent": "jarvis-commander",
                "mode": "offline",
                "model": "strix-security-core",
                "reply": f"⚡ [ઓફલાઇન મોડ] {reply_text}",
                "voice_ready": self._clean_for_voice(reply_text)
            }

        synth_res = self.offline_engine.synthesize(user_message)
        has_gujarati = any('\u0A80' <= c <= '\u0AFF' for c in user_message)
        reply = synth_res.get("response_gu") if has_gujarati else synth_res.get("response_en")
        if not reply:
            reply = synth_res.get("response_en") or synth_res.get("response_gu") or ""

        if not reply:
            reply = (
                "જય માતાજી અલ્પેશ સાહેબ! હાલમાં ઇન્ટરનેટ ઉપલબ્ધ નથી, પરંતુ આરાધ્યા ઓફલાઇન સિસ્ટમ સક્રિય છે. "
                "રોયલ એનફીલ્ડના તમામ પ્લેટફોર્મ્સ (J-Series 350, 650 Twins, Sherpa 450), ટોર્ક સ્પેસિફિકેશન, "
                "સ્પેરપાર્ટ્સ, સર્વિસ શિડ્યુલ અને લેપટોપ કંટ્રોલ ઉપલબ્ધ છે. હું આપને શું મદદ કરી શકું?"
            )

        formatted_reply = f"📱 [૧૦૦% ઓફલાઇન મોડ] {reply}"

        return {
            "agent": "aradhya-offline",
            "mode": "offline",
            "model": "aradhya-cognitive-core-v2",
            "reply": formatted_reply,
            "voice_ready": self._clean_for_voice(reply),
            "category": synth_res.get("category")
        }

    def _clean_for_voice(self, text: str) -> str:
        import re
        t = re.sub(r"```[\s\S]*?```", "", text)
        t = re.sub(r"`([^`]+)`", r"\1", t)
        t = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", t)
        t = re.sub(r"[#*_\-~>]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t


_hermes_relay: Optional[HermesRelayAgent] = None

def get_hermes_relay() -> HermesRelayAgent:
    global _hermes_relay
    if _hermes_relay is None:
        _hermes_relay = HermesRelayAgent()
    return _hermes_relay


if __name__ == "__main__":
    relay = get_hermes_relay()
    print("Testing Hermes Relay Agent...")
    print("Online status:", relay.is_online())
    test_queries = [
        "What is the oil capacity and tappet clearance of Royal Enfield Classic 350?",
        "Check laptop battery status",
        "જય માતાજી આરાધ્યા, J-Series 350 ની વિગતો આપો"
    ]
    for q in test_queries:
        res = relay.process_message(q)
        print(f"\n--- Query: {q} ---")
        print(f"Agent: {res['agent']} | Mode: {res['mode']} | Model: {res['model']}")
        print(f"Reply Preview: {res['reply'][:150]}...")
