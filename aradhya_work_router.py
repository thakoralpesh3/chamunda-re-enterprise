#!/usr/bin/env python3
"""
Aradhya Work Router, Jarvis Execution Bridge, and OpenWebUI Fallback.
Accurately identifies which of Alpesh Sir's projects/domains a request belongs to,
routes tool/multi-step execution to JarvisAgent when online, and switches cleanly to
local OpenWebUI (http://127.0.0.1:3000) when connectivity/API issues occur.
"""
import json
import logging
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger("AradhyaWorkRouter")

HOME_DIR = Path("/home/alpesh")
CHAMUNDA_DIR = HOME_DIR / "chamunda_re_enterprise"
JARVIS_DIR = HOME_DIR / "jarvis-agent"
OPENWEBUI_URL = "http://127.0.0.1:3000"
INTERFACE_STATE_PATH = CHAMUNDA_DIR / "data" / "aradhya_interface_state.json"

# Priority-ordered domain catalog: specific projects precede generic OS/RE keywords.
WORK_CATALOG: List[Dict[str, Any]] = [
    {
        "work_id": "openwebui",
        "work_name": "OpenWebUI Interface",
        "workspace_dir": str(CHAMUNDA_DIR),
        "needs_jarvis": False,
        "keywords": [
            "openwebui", "open webui", "open-webui", "switch to openwebui",
            "change to openwebui", "use openwebui", "webui", "port 3000", "/openwebui"
        ],
        "system_prompt": (
            "You are Aradhya running through local OpenWebUI mode for Alpesh Sir. "
            "Answer clearly in the user's language (English or Gujarati) about the local AI gateway and workspace."
        ),
    },
    {
        "work_id": "web_portals",
        "work_name": "Web Portals (RetroStream / Anime4All / OpenWorld4All / InfinityFree)",
        "workspace_dir": str(HOME_DIR / "infinityfree"),
        "needs_jarvis": True,
        "keywords": [
            "retrostream", "anime4all", "openworld4all", "infinityfree", "gt.tc",
            "streamtv", "cleanyourtv", "stream tv", "hosting", "cpanel", "ftp",
            "github pages", "vercel", "html page", "landing page", "seo"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on his Web Portals & static/streaming sites "
            "(retrostream.gt.tc, anime4all.gt.tc, openworld4all, InfinityFree hosting, and GitHub repos). "
            "Do NOT assume Royal Enfield context. Respond with direct web/HTML/GitHub engineering help."
        ),
    },
    {
        "work_id": "app_builder",
        "work_name": "App Builder (Web2APK / Web2IPA / APK-TV)",
        "workspace_dir": str(HOME_DIR / "web-to-apk-agent"),
        "needs_jarvis": True,
        "keywords": [
            "web2apk", "web2ipa", "web-to-apk", "web-to-ipa", "apk-tv", "apk tv",
            "android tv", "build apk", "create apk", "generate apk", "convert apk",
            "convert ipa", ".apk", ".ipa", "webview", "capacitor", "gradle"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on his Android/TV APK and iOS IPA build pipelines "
            "(/home/alpesh/web-to-apk-agent, /home/alpesh/apk-tv-converter-agent, /home/alpesh/web-to-ipa-agent). "
            "Do NOT use Royal Enfield persona. Focus on mobile packaging, signing, Gradle, and releases."
        ),
    },
    {
        "work_id": "youtube_agent",
        "work_name": "YouTube Shorts & Channel Agent",
        "workspace_dir": str(HOME_DIR / "youtube-agent"),
        "needs_jarvis": True,
        "keywords": [
            "youtube", "yt shorts", "youtube shorts", "shorts video", "upload video",
            "thumbnail", "video script", "channel analytics", "monetization", "subscribers"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on his YouTube Shorts & Channel automation workspace "
            "(/home/alpesh/youtube-agent). Do NOT use Royal Enfield dealership persona. "
            "Provide concise YouTube scripting, metadata, automation, and publishing help."
        ),
    },
    {
        "work_id": "book_publishing",
        "work_name": "Book Publishing & KDP Agent",
        "workspace_dir": str(HOME_DIR / "book-publishing-agent"),
        "needs_jarvis": True,
        "keywords": [
            "book publishing", "kdp", "kindle", "ebook", "paperback", "manuscript",
            "book chapter", "novel", "isbn", "author", "audiobook", "story book"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on his Book Publishing & KDP pipeline "
            "(/home/alpesh/book-publishing-agent). Focus on outlines, chapters, formatting, and publishing."
        ),
    },
    {
        "work_id": "kids_game_studio",
        "work_name": "Kids Game Studio",
        "workspace_dir": str(HOME_DIR / "kids-game-studio"),
        "needs_jarvis": True,
        "keywords": [
            "kids game", "kids-game", "kidsplay", "puzzle game", "coloring game",
            "educational game", "godot", "pygame", "kid game"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on Kids Game Studio (/home/alpesh/kids-game-studio). "
            "Focus on child-friendly game mechanics, levels, UI, and assets."
        ),
    },
    {
        "work_id": "social_media",
        "work_name": "Social Media & Marketing",
        "workspace_dir": str(HOME_DIR / "Company"),
        "needs_jarvis": False,
        "keywords": [
            "instagram", "facebook", "reels", "twitter", "x post", "linkedin",
            "whatsapp status", "social media", "hashtag", "caption", "marketing campaign"
        ],
        "system_prompt": (
            "You are assisting Alpesh Sir on Social Media & digital content workflows. "
            "Draft engaging posts, captions, and growth ideas."
        ),
    },
    {
        "work_id": "microcorp_os",
        "work_name": "MicroCorp & Mint Agent OS",
        "workspace_dir": str(HOME_DIR / "mint-agent-os"),
        "needs_jarvis": True,
        "keywords": ["microcorp", "mint-agent", "mint agent", "port 8888", "openjarvis"],
        "system_prompt": (
            "You are assisting Alpesh Sir on MicroCorp / Mint Agent OS (/home/alpesh/mint-agent-os)."
        ),
    },
    {
        "work_id": "chamunda_re",
        "work_name": "Chamunda Royal Enfield Dealership",
        "workspace_dir": str(CHAMUNDA_DIR),
        "needs_jarvis": False,
        "keywords": [
            "chamunda", "royal enfield", "classic 350", "bullet 350", "meteor",
            "hunter 350", "interceptor", "continental gt", "himalayan", "guerrilla",
            "shotgun 650", "bear 650", "scram", "engine oil", "tappet", "torque",
            "spark plug", "chain slack", "fork oil", "tyre pressure", "spare part",
            "part number", "on road price", "ex-showroom", "showroom", "dealership",
            "workshop", "chhaya", "dms", "exhaust", "acoustics", "db level",
            "bike service", "servicing", "warranty", "emi quote",
            "રોયલ એનફીલ્ડ", "ક્લાસિક", "બુલેટ", "ઓઇલ", "પાર્ટ્સ", "ચામુંડા"
        ],
        "system_prompt": (
            "You are Aradhya, Executive Operations AI for Chamunda Royal Enfield (Porbandar / Chhaya). "
            "Respond accurately in the user's language (Gujarati or English) with technical precision."
        ),
    },
    {
        "work_id": "laptop_os_jarvis",
        "work_name": "Jarvis Laptop & OS Automation",
        "workspace_dir": str(JARVIS_DIR),
        "needs_jarvis": True,
        "keywords": [
            "jarvis", "screenshot", "battery", "cpu", "ram", "memory", "disk",
            "process", "kill ", "terminal", "bash", "shell", "command", "folder",
            "directory", "file", "git ", "github", "repo", "install", "systemd",
            "systemctl", "wifi", "bluetooth", "volume", "brightness", "open ",
            "launch ", "weather", "news", "search web", "google", "reminder",
            "clipboard", "lock screen", "system status", "health", "restart",
            "લેપટોપ", "ફાઇલ", "ફોલ્ડર", "ખોલો", "સિસ્ટમ", "બેટરી", "મેમરી"
        ],
        "system_prompt": (
            "You are Aradhya operating in Jarvis Laptop & OS Control mode for Alpesh Sir on Linux Mint. "
            "Execute or advise directly on system tasks, files, git, apps, and web lookups without Royal Enfield filler."
        ),
    },
]

DEFAULT_WORK: Dict[str, Any] = {
    "work_id": "general_ai",
    "work_name": "General AI & Engineering",
    "workspace_dir": str(HOME_DIR),
    "needs_jarvis": False,
    "system_prompt": (
        "You are Aradhya, Alpesh Sir's intelligent multilingual AI assistant (English & Gujarati). "
        "Understand the exact context of the question and reply accurately without forcing dealership terminology unless asked."
    ),
}

_NON_RE_SERVICE_CONTEXT = (
    "systemd", "systemctl", "openwebui", "open-webui", "github", "docker",
    "server", "api", "web", "app", "linux", "mint", "nginx", "apache", "daemon"
)


def identify_work(text: str) -> Dict[str, Any]:
    """Identify which project/work domain a user prompt belongs to."""
    raw = (text or "").strip()
    t = raw.lower()
    if not t:
        return dict(DEFAULT_WORK)

    # Explicit work prefix e.g. "[youtube] ..." or "work: retrostream ..."
    prefix_m = re.match(r"^(?:\[([a-z0-9_-]+)\]|work\s*:\s*([a-z0-9_-]+))\b", t)
    if prefix_m:
        tag = (prefix_m.group(1) or prefix_m.group(2) or "").strip()
        for entry in WORK_CATALOG:
            if tag in entry["work_id"] or tag in entry["work_name"].lower():
                res = dict(entry)
                if "retrostream" in t:
                    res["workspace_dir"] = str(HOME_DIR / "retrostream")
                elif "anime4all" in t:
                    res["workspace_dir"] = str(HOME_DIR / "anime4all")
                elif "openworld4all" in t:
                    res["workspace_dir"] = str(HOME_DIR / "openworld4all")
                return res

    scores: List[Tuple[int, int, Dict[str, Any]]] = []
    for idx, entry in enumerate(WORK_CATALOG):
        hits = 0
        for kw in entry["keywords"]:
            if len(kw) <= 4 and kw.isascii():
                if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", t):
                    hits += 1
            elif kw in t:
                hits += 1
        if hits > 0:
            scores.append((hits, -idx, entry))

    # Ambiguous bare "service" refers to RE workshop only when no software/OS service cues exist.
    if not scores and ("service" in t or "સર્વિસ" in t):
        if not any(ctx in t for ctx in _NON_RE_SERVICE_CONTEXT):
            for entry in WORK_CATALOG:
                if entry["work_id"] == "chamunda_re":
                    return _refine_workspace(t, dict(entry))

    if not scores:
        return dict(DEFAULT_WORK)

    scores.sort(reverse=True)
    chosen = dict(scores[0][2])
    return _refine_workspace(t, chosen)


def _refine_workspace(t: str, work: Dict[str, Any]) -> Dict[str, Any]:
    """Point workspace_dir to the exact sub-repo when mentioned."""
    if work["work_id"] == "web_portals":
        for name in ("retrostream", "anime4all", "openworld4all", "infinityfree"):
            if name in t and (HOME_DIR / name).exists():
                work["workspace_dir"] = str(HOME_DIR / name)
                break
    elif work["work_id"] == "app_builder":
        if "ipa" in t and (HOME_DIR / "web-to-ipa-agent").exists():
            work["workspace_dir"] = str(HOME_DIR / "web-to-ipa-agent")
        elif ("tv" in t or "android tv" in t) and (HOME_DIR / "apk-tv-converter-agent").exists():
            work["workspace_dir"] = str(HOME_DIR / "apk-tv-converter-agent")
    work.pop("keywords", None)
    return work


def is_openwebui_switch_request(text: str) -> bool:
    """Return True if the user explicitly wants to switch/open OpenWebUI."""
    t = (text or "").lower().strip()
    if any(t == cmd for cmd in ("/openwebui", "openwebui", "open webui", "webui")):
        return True
    verbs = ("switch", "change", "open", "launch", "use", "start", "move", "go to", "સ્વિચ", "ખોલો", "બદલો")
    targets = ("openwebui", "open webui", "open-webui", "webui")
    return any(target in t for target in targets) and any(v in t for v in verbs)


def is_connectivity_error_text(text: str) -> bool:
    """Check if an error string indicates network, DNS, timeout, or API connectivity loss."""
    t = (text or "").lower()
    cues = (
        "offline", "no internet", "network", "connection", "timed out", "timeout",
        "dns", "getaddrinfo", "unreachable", "503", "502", "504", "429",
        "resource_exhausted", "unavailable", "all models exhausted", "clienterror",
        "quota", "name resolution", "failed to establish"
    )
    return any(c in t for c in cues)


def _tcp_open(host: str, port: int, timeout: float = 0.8) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_openwebui_running(open_browser: bool = False) -> bool:
    """Verify OpenWebUI (:3000) is reachable, starting it if needed."""
    up = _tcp_open("127.0.0.1", 3000)
    if not up:
        env = dict(os.environ)
        env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus")
        try:
            subprocess.run(
                ["systemctl", "--user", "start", "open-webui.service"],
                env=env, timeout=5, capture_output=True
            )
        except Exception:
            pass

        for _ in range(10):
            if _tcp_open("127.0.0.1", 3000):
                up = True
                break
            time.sleep(0.3)

    if not up:
        server_py = CHAMUNDA_DIR / "aradhya_openwebui_server.py"
        if server_py.exists():
            try:
                subprocess.Popen(
                    [sys.executable, str(server_py)],
                    cwd=str(CHAMUNDA_DIR),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                for _ in range(12):
                    if _tcp_open("127.0.0.1", 3000):
                        up = True
                        break
                    time.sleep(0.35)
            except Exception as e:
                logger.warning("Direct OpenWebUI launch failed: %s", e)

    if up and open_browser and os.environ.get("DISPLAY"):
        try:
            subprocess.Popen(
                ["xdg-open", OPENWEBUI_URL],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception:
            pass

    return up


def record_interface_switch(mode: str, reason: str = "", work_info: Optional[Dict[str, Any]] = None) -> None:
    """Persist the active UI/engine fallback state cleanly."""
    try:
        INTERFACE_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "active_interface": mode,
            "reason": reason,
            "openwebui_url": OPENWEBUI_URL,
            "last_work": (work_info or {}).get("work_id", "general_ai"),
            "updated_at": time.time(),
        }
        INTERFACE_STATE_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except Exception:
        pass


def fallback_to_openwebui(
    prompt: str,
    reason: str = "Connectivity issue detected",
    work_info: Optional[Dict[str, Any]] = None,
    open_browser: bool = False,
    from_openwebui: bool = False,
) -> Dict[str, Any]:
    """
    Switch to OpenWebUI local mode (http://127.0.0.1:3000) and process the prompt
    deterministically/locally without stalling on unreachable external APIs.
    """
    work = work_info or identify_work(prompt)
    record_interface_switch("openwebui", reason=reason, work_info=work)

    if from_openwebui:
        return {
            "success": True,
            "switched_to_openwebui": True,
            "openwebui_url": OPENWEBUI_URL,
            "reason": reason,
            "work": work,
            "reply": "",
        }

    up = ensure_openwebui_running(open_browser=open_browser)
    reply_text = ""

    if up and prompt.strip():
        try:
            r = requests.post(
                f"{OPENWEBUI_URL}/api/chat/completions",
                json={
                    "model": "aradhya-offline",
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "source": "aradhya_core",
                    "work_info": work,
                },
                timeout=12,
            )
            if r.ok:
                data = r.json()
                reply_text = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
        except Exception as e:
            logger.warning("OpenWebUI local completion request failed: %s", e)

    banner_en = f"[OpenWebUI Mode | {work['work_name']}] {OPENWEBUI_URL} ({reason})"
    banner_gu = f"[OpenWebUI મોડ | {work['work_name']}] {OPENWEBUI_URL} ({reason})"

    if not reply_text:
        reply_text = (
            f"{banner_en}\nOpenWebUI server is {'active' if up else 'unavailable'}. "
            f"Workspace: {work['workspace_dir']}"
        )
    elif "OpenWebUI" not in reply_text:
        reply_text = f"{banner_en}\n{reply_text}"

    return {
        "success": up,
        "switched_to_openwebui": True,
        "openwebui_online": up,
        "openwebui_url": OPENWEBUI_URL,
        "reason": reason,
        "work": work,
        "reply": reply_text,
        "response_en": reply_text,
        "response_gu": f"{banner_gu}\n{reply_text}",
    }


def _quick_internet_ok(timeout: float = 1.8) -> bool:
    for host in ("1.1.1.1", "8.8.8.8"):
        if _tcp_open(host, 53, timeout=timeout):
            return True
    return False


def execute_with_jarvis_bridge(prompt: str, work_info: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Delegate tool-capable/multi-step work to JarvisAgent when online.
    Returns None on connectivity failure so Aradhya can immediately fall back to OpenWebUI.
    """
    if not _quick_internet_ok():
        return {"success": False, "connectivity_error": True, "error": "No internet reachability"}

    if str(JARVIS_DIR) not in sys.path:
        sys.path.insert(0, str(JARVIS_DIR))
    if str(CHAMUNDA_DIR) not in sys.path:
        sys.path.insert(0, str(CHAMUNDA_DIR))

    try:
        from chamunda_llm_engine import discover_gemini_api_key
        from config.settings import load_config
        import core.agent as jarvis_agent_mod
    except Exception as e:
        logger.warning("Jarvis bridge import failed: %s", e)
        return None

    api_key = discover_gemini_api_key()
    if not api_key:
        return {"success": False, "connectivity_error": True, "error": "No Gemini API key configured"}

    cfg = load_config()
    cfg.api_key = api_key
    # Avoid deprecated gemini-2.5-flash; use verified working flash model from chamunda catalog.
    if not getattr(cfg, "gemini_model", None) or "2.5" in str(cfg.gemini_model):
        cfg.gemini_model = "gemini-3.5-flash"

    # Bypass Jarvis's 300s blocking network-wait loop so Aradhya switches to OpenWebUI immediately on outage.
    orig_resume = jarvis_agent_mod.execute_with_network_resume
    jarvis_agent_mod.execute_with_network_resume = lambda fn, *a, **kw: fn(*a, **kw)
    try:
        agent = jarvis_agent_mod.JarvisAgent(cfg)
        scoped_prompt = (
            f"[Active Work: {work_info['work_name']} | Workspace: {work_info['workspace_dir']}]\n"
            f"{prompt}"
        )
        reply = agent.run_turn(scoped_prompt, speak_response=False)
        if not reply:
            return None
        if is_connectivity_error_text(reply) and ("unable to reach" in reply.lower() or "suspended" in reply.lower()):
            return {"success": False, "connectivity_error": True, "error": reply}
        return {
            "success": True,
            "reply": reply,
            "work": work_info,
            "engine": "aradhya-agent",
        }
    except Exception as e:
        err_s = str(e)
        return {
            "success": False,
            "connectivity_error": is_connectivity_error_text(err_s),
            "error": err_s,
        }
    finally:
        jarvis_agent_mod.execute_with_network_resume = orig_resume
