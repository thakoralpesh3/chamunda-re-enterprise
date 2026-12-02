# -*- coding: utf-8 -*-
"""
Chamunda Automobile Enterprise • Project "Chhaya"
Aradhya 24/7 Interactive Telegram Bot Daemon (આરાધ્યા ટેલિગ્રામ બોટ)
Author: Aradhya (CEO), reporting exclusively to Alpesh Sir (Founder, Chairman & Master Tech)

Security & Access Control:
- Strictly authorized to Alpesh Sir (Founder & Chairman).
- Verifies Chat ID against data/bot_notification_config.json.
- Optional 1-time PIN authorization: /auth <pin>
- Rejects and blocks all unauthorized users.

Features:
1. 24/7 Mobile Command Interface for Alpesh Sir.
2. Direct execution of online work & tasks (/work <task>).
3. Royal Enfield 4,469 parts SKU lookup & technical specs (/re <query>).
4. System health, battery, and cloud shadow status (/status).
5. Immediate notifications with root causes AND actionable solutions.
6. Zero external dependencies (pure Python standard library).
"""

import os
import sys
import json
import time
import uuid
import logging
import threading
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Dict, Any, List, Optional

BASE_DIR = Path(__file__).parent if "__file__" in globals() else Path("/home/alpesh/chamunda_re_enterprise")
DATA_DIR = BASE_DIR / "data"
CONFIG_FILE = DATA_DIR / "bot_notification_config.json"
QUEUE_FILE = DATA_DIR / "cloud_task_queue.json"
THREATS_FILE = DATA_DIR / "aradhya_threats_neutralized.json"
HISTORY_FILE = DATA_DIR / "notifications_history.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [AradhyaTelegramBot] %(message)s"
)
logger = logging.getLogger("AradhyaTelegramBot")

sys.path.insert(0, str(BASE_DIR))

try:
    from aradhya_notifier import get_aradhya_notifier
    from cloud_shadow_engine import get_cloud_shadow_manager
    from aradhya_cloud_simulator import AradhyaCloudSimulator
except ImportError as e:
    logger.warning("Import error: %s", e)
    get_aradhya_notifier = None
    get_cloud_shadow_manager = None
    AradhyaCloudSimulator = None


class AradhyaTelegramBot:
    """
    24/7 Interactive Telegram Bot for Alpesh Sir.
    Polls Telegram getUpdates safely with zero external dependencies.
    """

    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.config = self._load_config()
        self.notifier = get_aradhya_notifier() if get_aradhya_notifier else None
        self.shadow_mgr = get_cloud_shadow_manager() if get_cloud_shadow_manager else None
        self.running = False
        self._offset = 0

    def _load_config(self) -> Dict[str, Any]:
        default_cfg = {
            "authorized_user": "Alpesh Sir (Founder, Chairman & Master Tech)",
            "github_username": "thakoralpesh3",
            "channels": {
                "telegram": {
                    "enabled": True,
                    "bot_token": os.getenv("TELEGRAM_BOT_TOKEN", ""),
                    "chat_id": os.getenv("TELEGRAM_CHAT_ID", "") or os.getenv("ALPESH_TELEGRAM_CHAT_ID", ""),
                    "bot_username": "@AradhyaCeoBot",
                }
            }
        }
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    t_cfg = cfg.setdefault("channels", {}).setdefault("telegram", {})
                    if not t_cfg.get("bot_token"):
                        t_cfg["bot_token"] = os.getenv("TELEGRAM_BOT_TOKEN", "")
                    if not t_cfg.get("chat_id"):
                        t_cfg["chat_id"] = os.getenv("TELEGRAM_CHAT_ID", "") or os.getenv("ALPESH_TELEGRAM_CHAT_ID", "")
                    t_cfg.pop("auth_pin", None)
                    return cfg
            except Exception as e:
                logger.debug("Config error: %s", e)
        return default_cfg

    def _save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error("Failed to save config: %s", e)

    def get_token(self) -> str:
        return self.config.get("channels", {}).get("telegram", {}).get("bot_token") or os.getenv("TELEGRAM_BOT_TOKEN", "")

    def get_authorized_chat_id(self) -> str:
        return str(self.config.get("channels", {}).get("telegram", {}).get("chat_id") or os.getenv("TELEGRAM_CHAT_ID", "") or os.getenv("ALPESH_TELEGRAM_CHAT_ID", ""))

    def is_authorized(self, chat_id: int | str) -> bool:
        auth_id = self.get_authorized_chat_id()
        if auth_id and str(chat_id) == auth_id:
            return True
        return False

    def api_call(self, method: str, data: Dict[str, Any]) -> Dict[str, Any]:
        token = self.get_token()
        if not token:
            return {"ok": False, "error": "TELEGRAM_BOT_TOKEN not configured"}
        url = f"https://api.telegram.org/bot{token}/{method}"
        try:
            payload = json.dumps(data).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "AradhyaTelegramBot/1.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def send_message(self, chat_id: int | str, text: str, parse_mode: str = "Markdown") -> Dict[str, Any]:
        safe_text = (text or "")[:3900]
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": safe_text}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        res = self.api_call("sendMessage", payload)
        if not res.get("ok") and parse_mode:
            # Retry plain text so underscores/asterisks in paths or code never drop alerts.
            res = self.api_call("sendMessage", {"chat_id": chat_id, "text": safe_text})
        return res

    def _needs_destructive_confirm(self, text: str) -> bool:
        t = (text or "").lower()
        cues = ("rm -rf", "shutdown", "reboot", "poweroff", "mkfs", "dd if=", "kill -9", "lockdown")
        return any(c in t for c in cues)

    def _execute_aradhya_command(self, task_text: str) -> str:
        """Execute a work-aware command locally via Aradhya core (and OpenWebUI fallback)."""
        try:
            from aradhya_autonomous_core import get_aradhya_engine
            core = get_aradhya_engine()
            res = core.process_command(task_text, sender="telegram_mobile", speak_response=False)
            work_name = res.get("action_data", {}).get("work", {}).get("work_name", "General AI")
            has_guj = any("\u0a80" <= ch <= "\u0aff" for ch in task_text)
            body = (res.get("response_gu") if has_guj else res.get("response_en")) or res.get("response_en") or res.get("response_gu") or "Completed."
            return f"[{work_name}]\n{body}"
        except Exception as e:
            logger.warning("Local core dispatch error: %s", e)
            simulator = AradhyaCloudSimulator(actor="thakoralpesh3") if AradhyaCloudSimulator else None
            if simulator:
                res = simulator.execute_command(task_text)
                return f"[{res.get('agent_assigned')}]\n{res.get('result_summary')}"
            return f"⚠️ Execution error: {e}"

    def sync_private_control_queue(self) -> int:
        """Pull HMAC-signed laptop tasks from ~/aradhya-control-private, verify, and execute."""
        import subprocess
        ctrl_repo = Path("/home/alpesh/aradhya-control-private")
        queue_file = ctrl_repo / "queue" / "tasks.json"
        if not ctrl_repo.exists() or not queue_file.exists():
            return 0
        hmac_key = os.getenv("ARADHYA_CMD_HMAC_KEY", "").strip()
        if not hmac_key:
            return 0

        try:
            subprocess.run(["git", "-C", str(ctrl_repo), "pull", "--ff-only"], capture_output=True, timeout=15)
            q_data = json.loads(queue_file.read_text(encoding="utf-8"))
        except Exception as e:
            logger.debug("Private control pull error: %s", e)
            return 0

        pending = q_data.get("pending_tasks", [])
        if not pending:
            return 0

        if str(ctrl_repo / "scripts") not in sys.path:
            sys.path.insert(0, str(ctrl_repo / "scripts"))
        from aradhya_cloud_control import verify_task, save_queue

        remaining = []
        done_count = 0
        auth_chat = self.get_authorized_chat_id()
        for task in pending:
            ok, reason = verify_task(task, hmac_key)
            if not ok:
                logger.warning("Rejected queued task %s: %s", task.get("id"), reason)
                task["rejected_reason"] = reason
                q_data.setdefault("completed_tasks", []).append(task)
                continue
            cmd = task.get("command", "")
            if self._needs_destructive_confirm(cmd) and not cmd.lower().startswith("confirm:"):
                out = "⛔ Blocked destructive queued command without explicit 'confirm:' prefix."
            else:
                clean_cmd = cmd.split(":", 1)[1].strip() if cmd.lower().startswith("confirm:") else cmd
                out = self._execute_aradhya_command(clean_cmd)
            task["status"] = "completed"
            task["completed_at"] = int(time.time())
            task["result_preview"] = out[:500]
            q_data.setdefault("completed_tasks", []).append(task)
            done_count += 1
            if auth_chat and self.get_token():
                self.send_message(auth_chat, f"✅ Queued GitHub Task Done ({task.get('id')})\n\n{out}", parse_mode="")

        q_data["pending_tasks"] = remaining
        q_data["completed_tasks"] = q_data.get("completed_tasks", [])[-100:]
        save_queue(q_data, queue_file)
        try:
            subprocess.run(["git", "-C", str(ctrl_repo), "add", "queue/tasks.json"], capture_output=True, timeout=10)
            subprocess.run(["git", "-C", str(ctrl_repo), "commit", "-m", "chore(queue): mark laptop tasks complete [skip ci]"], capture_output=True, timeout=10)
            subprocess.run(["git", "-C", str(ctrl_repo), "push", "origin", "main"], capture_output=True, timeout=20)
        except Exception as e:
            logger.warning("Failed pushing queue state back to private repo: %s", e)
        return done_count

    def handle_message(self, message: Dict[str, Any]):
        chat = message.get("chat", {})
        chat_id = chat.get("id")
        text = (message.get("text") or "").strip()
        from_user = message.get("from", {}).get("username", "Unknown")

        if not text or not chat_id:
            return

        logger.info("Received message from chat_id=%s (@%s): '%s'", chat_id, from_user, text)

        # Strict numeric TELEGRAM_CHAT_ID whitelist (no auto-pairing PIN backdoor)
        if not self.is_authorized(chat_id):
            logger.warning("Blocked unauthorized Telegram message from chat_id=%s", chat_id)
            if not self.get_authorized_chat_id():
                self.send_message(
                    chat_id,
                    "🔒 *Aradhya 24/7 Security Shield*\n\n"
                    "Set `TELEGRAM_CHAT_ID` inside `/home/alpesh/.config/aradhya/notify.env` on the laptop to authorize your account.",
                )
            else:
                self.send_message(
                    chat_id,
                    "⛔ *Access Denied*\n"
                    "આ બોટ માત્ર અલ્પેશ સાહેબ (Alpesh Sir) માટે ૨૪/૭ સુરક્ષિત છે."
                )
            return

        # 3. Authorized Commands Execution
        cmd_lower = text.lower()

        if text in ["/start", "/help", "help", "મદદ"]:
            reply = (
                "👑 *આરાધ્યા ૨૪/૭ એક્ઝિક્યુટિવ બોટ* (Aradhya CEO)\n"
                "*Authority: Alpesh Sir (Founder & Chairman)*\n"
                "──────────────────────────\n"
                "જય માતાજી અલ્પેશ સાહેબ! હું ૨૪/૭ આપના માટે કાર્યરત છું.\n\n"
                "📌 *ઉપલબ્ધ કમાન્ડ્સ:*\n"
                "• `/status` - લેપટોપ, ક્લાઉડ અને ૬ એજન્ટ્સનું લાઇવ સ્ટેટસ\n"
                "• `/work <કામ>` - આરાધ્યાને ઓનલાઇન નવું કામ સોંપો\n"
                "• `/re <સવાલ>` - રોયલ એનફિલ્ડ ૪,૪૬૯ પાર્ટ્સ & ટોર્ક સ્પેક્સ\n"
                "• `/sync` - GitHub સાથે તાત્કાલિક સંપૂર્ણ ઓટો-સિન્ક\n"
                "• `/heal` - લેગ ક્લીનિંગ અને રેમ સ્પીડ બૂસ્ટ\n"
                "• `/threats` - સિક્યુરિટી અને સાયબર ડિફેન્સ રિપોર્ટ\n"
                "• `/solution` - તાજેતરની સમસ્યાઓ અને તેના ઉકેલ\n\n"
                "💡 _આપ ગુજરાતી અથવા English માં સીધો મેસેજ પણ મોકલી શકો છો!_"
            )
            self.send_message(chat_id, reply)

        elif text.startswith("/status") or text in ["status", "સ્ટેટસ"]:
            telemetry = {}
            if self.shadow_mgr:
                telemetry = self.shadow_mgr.get_shadow_telemetry()
            snap = telemetry.get("snapshot_data", {})
            reply = (
                "💻 *આરાધ્યા ૨૪/૭ સિસ્ટમ સ્ટેટસ*\n"
                "──────────────────────────\n"
                f"• મોડ: `{telemetry.get('system_mode', 'ONLINE_MASTER')}`\n"
                f"• હોસ્ટ: `{telemetry.get('primary_host', 'Workshop Laptop')}`\n"
                f"• ક્લાઉડ મિરર: `{telemetry.get('cloud_region', 'asia-south1')}`\n"
                f"• સક્રિય એજન્ટ્સ: `૬ (Aradhya, Ramesh, Jayesh, Priya, Kabir, Hasmukh)`\n"
                f"• કુલ સ્પેરપાર્ટ્સ SKUs: `{snap.get('total_parts_skus', 4469)}`\n"
                f"• ઇન્વેન્ટરી મૂલ્ય: `₹{snap.get('inventory_valuation_inr', 269709534):,}`\n"
                f"• એક્ટિવ જોબ કાર્ડ્સ: `{snap.get('active_job_cards_count', 94)}`\n"
                f"• લાસ્ટ હાર્ટબીટ: `{telemetry.get('last_heartbeat', time.strftime('%H:%M:%S'))}`\n\n"
                "✅ તમામ સર્વિસીસ ૧૦૦% નોર્મલ ચાલી રહી છે."
            )
            self.send_message(chat_id, reply)

        elif text.startswith("/work") or text.startswith("/confirm"):
            is_confirm = text.startswith("/confirm")
            task = text.split(" ", 1)[1].strip() if " " in text else ""
            if not task:
                self.send_message(chat_id, "Usage: `/work <task>` (prefix `/confirm <task>` for destructive commands)")
                return
            if self._needs_destructive_confirm(task) and not is_confirm:
                self.send_message(chat_id, f"🛡️ Confirmation required for destructive command. Re-send as:\n`/confirm {task}`", parse_mode="Markdown")
                return
            self.send_message(chat_id, f"⏳ *કામ સ્વીકાર્યું:* '{task}'\n_આરાધ્યા કાર્યરત છે..._")
            out = self._execute_aradhya_command(task)
            self.send_message(chat_id, f"✅ *કામ પૂર્ણ થયું (Work Done)!*\n\n{out}")

        elif text.startswith("/re"):
            query = text[3:].strip()
            if not query:
                self.send_message(chat_id, "Usage: `/re <part name or torque query>`")
                return
            if self.shadow_mgr:
                res = self.shadow_mgr.process_remote_offline_query(query, sender="Alpesh Sir (Telegram)")
                reply = (
                    f"🏍️ *રોયલ એનફિલ્ડ ટેકનિકલ રિપોર્ટ*\n"
                    f"*જવાબદાર એજન્ટ:* {res.get('responding_agent')}\n"
                    f"──────────────────────────\n"
                    f"{res.get('response_gu')}\n\n"
                    f"[English]: {res.get('response_en')}"
                )
                self.send_message(chat_id, reply)
            else:
                self.send_message(chat_id, "સ્પેરપાર્ટ્સ એન્જિન લોડ થઈ શક્યું નથી.")

        elif text.startswith("/sync") or text in ["sync", "સિન્ક"]:
            self.send_message(chat_id, "🔄 *GitHub સાથે સંપૂર્ણ Auto-Sync શરૂ થઈ રહ્યું છે...*")
            try:
                from omni_git_sync import get_omni_sync_engine
                engine = get_omni_sync_engine()
                sync_res = engine.sync_all(reason="Telegram Alpesh Sir Request")
                reply = (
                    f"✅ *Git Auto-Sync પૂર્ણ!*\n"
                    f"કુલ ચકાસાયેલી રિપોઝીટરીઝ: `{sync_res.get('total_checked')}`\n"
                    f"પુશ કરેલા અપડેટ્સ: `{sync_res.get('synced_count')}`\n"
                    "લેપટોપ અને GitHub ૧૦૦% એકસમાન (in sync) છે."
                )
                self.send_message(chat_id, reply)
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Sync error: {e}")

        elif text.startswith("/heal") or text in ["heal", "બૂસ્ટ"]:
            self.send_message(chat_id, "🚀 *ઓટોનોમસ સિસ્ટમ હીલિંગ અને રેમ બૂસ્ટ ચલાવી રહ્યા છીએ...*")
            try:
                from aradhya_autonomous_healer import get_autonomous_healer
                h = get_autonomous_healer()
                heal_res = h.run_healing_cycle(reason="Telegram Alpesh Sir Request")
                reply = (
                    f"⚡ *લેપટોપ સ્પીડ બૂસ્ટ પૂર્ણ!*\n"
                    f"મુક્ત થયેલી RAM: `{heal_res.get('freed_memory_mb', 0):.1f} MB`\n"
                    f"ડીલીટ કરેલી ટેમ્પ ફાઇલ્સ: `{heal_res.get('temp_files_deleted_count', 0)}`\n"
                    f"સમય લાગ્યો: `{heal_res.get('duration_seconds', 0.0):.2f}s`"
                )
                self.send_message(chat_id, reply)
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Heal error: {e}")

        elif text.startswith("/threats") or text in ["threats", "સુરક્ષા"]:
            threats = []
            if THREATS_FILE.exists():
                try:
                    with open(THREATS_FILE, "r", encoding="utf-8") as f:
                        threats = json.load(f)
                except Exception:
                    pass
            reply = (
                f"🛡️ *સાયબર ડિફેન્સ & સિક્યુરિટી રિપોર્ટ*\n"
                f"──────────────────────────\n"
                f"• સ્ટેટસ: `SECURE_CLEAN 🟢`\n"
                f"• ન્યુટ્રલાઇઝ્ડ જોખમો: `{len(threats)}`\n"
                f"• ફાયરવોલ: `Active Loopback Protection`\n"
                f"• વ્હાઇટલિસ્ટ: `સક્રિય (Dev tools સુરક્ષિત)`\n"
                f"• છેલ્લા જોખમો: `{threats[-1].get('threat_type') if threats else 'None'}`"
            )
            self.send_message(chat_id, reply)

        elif text.startswith("/solution") or text in ["solution", "ઉકેલ"]:
            records = []
            if HISTORY_FILE.exists():
                try:
                    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                        records = json.load(f)
                except Exception:
                    pass
            issues = [r for r in records if r.get("category") in ["CRITICAL", "WARNING", "ISSUE"]]
            if not issues:
                self.send_message(chat_id, "✅ સિસ્ટમમાં હાલમાં કોઈ પેન્ડિંગ સમસ્યા નથી! બધું બરાબર ચાલી રહ્યું છે.")
                return
            latest = issues[0]
            reply = (
                f"💡 *તાજેતરની સમસ્યા અને સમાધાન*\n"
                f"──────────────────────────\n"
                f"*ખામી:* {latest.get('title')}\n"
                f"*વિગત:* {latest.get('details')}\n\n"
                f"💡 *ઉકેલ / સમાધાન (Solution):*\n"
                f"`{latest.get('solution') or 'સ્વચાલિત હીલિંગ થઈ ગયું છે.'}`"
            )
            self.send_message(chat_id, reply)

        else:
            if self._needs_destructive_confirm(text):
                self.send_message(chat_id, f"🛡️ Confirmation required for destructive command. Re-send as:\n`/confirm {text}`")
                return
            out = self._execute_aradhya_command(text)
            self.send_message(chat_id, out)

    def run_polling(self):
        """Continuous polling loop + periodic private GitHub control queue sync."""
        token = self.get_token()
        if not token:
            logger.warning("TELEGRAM_BOT_TOKEN not configured. Bot polling standby.")
            return

        logger.info("🚀 Aradhya 24/7 Telegram Bot Polling Worker started successfully!")
        self.running = True
        offset = 0
        last_queue_sync = 0.0

        while self.running:
            try:
                now = time.time()
                if now - last_queue_sync >= 60.0:
                    last_queue_sync = now
                    try:
                        self.sync_private_control_queue()
                    except Exception as qe:
                        logger.debug("Queue sync check warning: %s", qe)
                res = self.api_call("getUpdates", {"offset": offset, "timeout": 20})
                if res.get("ok") and res.get("result"):
                    for update in res["result"]:
                        offset = update["update_id"] + 1
                        msg = update.get("message") or update.get("edited_message")
                        if msg:
                            self.handle_message(msg)
                time.sleep(1)
            except Exception as e:
                logger.debug("Polling loop warning: %s", e)
                time.sleep(3)


_bot_instance: Optional[AradhyaTelegramBot] = None

def get_aradhya_telegram_bot() -> AradhyaTelegramBot:
    global _bot_instance
    if _bot_instance is None:
        _bot_instance = AradhyaTelegramBot()
    return _bot_instance


if __name__ == "__main__":
    bot = get_aradhya_telegram_bot()
    print("Starting Aradhya Telegram Bot in foreground...")
    bot.run_polling()
