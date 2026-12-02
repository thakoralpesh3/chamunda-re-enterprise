#!/usr/bin/env python3
"""Focused security & routing tests for Option 3 (2-Way Telegram Bot + Private GitHub Queue)."""
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, "/home/alpesh/aradhya-control-private/scripts")
sys.path.insert(0, "/home/alpesh/chamunda_re_enterprise")

from aradhya_cloud_control import sign_task, verify_task, infer_work_id
from aradhya_telegram_bot import AradhyaTelegramBot


class TestOption3ControlPlane(unittest.TestCase):
    def test_hmac_sign_and_tamper_detection(self):
        key = "test-secret-hmac-key"
        now = int(time.time())
        task = {
            "id": "TASK-1",
            "work_id": "web_portals",
            "command": "check retrostream deploy",
            "created_at": now,
            "expires_at": now + 300,
        }
        task["hmac"] = sign_task(task, key)
        ok, reason = verify_task(task, key)
        self.assertTrue(ok, reason)

        tampered = dict(task, command="rm -rf /")
        ok2, _ = verify_task(tampered, key)
        self.assertFalse(ok2)

        expired = dict(task, expires_at=now - 10)
        expired["hmac"] = sign_task(expired, key)
        ok3, reason3 = verify_task(expired, key)
        self.assertFalse(ok3)
        self.assertIn("expired", reason3.lower())

        self.assertEqual(infer_work_id("check retrostream links"), "web_portals")
        self.assertEqual(infer_work_id("create youtube shorts script"), "youtube_agent")

    def test_telegram_security_and_dispatch(self):
        bot = AradhyaTelegramBot()
        sent = []
        bot.send_message = lambda cid, text, parse_mode="Markdown": sent.append((cid, text)) or {"ok": True}

        with patch.object(bot, "get_authorized_chat_id", return_value="12345"):
            # Stranger trying old default PIN must be rejected
            bot.handle_message({"chat": {"id": 99999}, "text": "/auth 7874"})
            self.assertIn("Access Denied", sent[-1][1])

            # Destructive command without /confirm must fail closed
            bot.handle_message({"chat": {"id": 12345}, "text": "/work sudo shutdown -h now"})
            self.assertIn("Confirmation required", sent[-1][1])

            # Safe command routes through _execute_aradhya_command
            with patch.object(bot, "_execute_aradhya_command", return_value="[web_portals]\nOK"):
                bot.handle_message({"chat": {"id": 12345}, "text": "/work check retrostream"})
            self.assertIn("[web_portals]", sent[-1][1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
