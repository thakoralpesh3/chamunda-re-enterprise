#!/usr/bin/env python3
"""Focused smoke & routing tests for Aradhya work identification, Gemini fix, and OpenWebUI fallback."""
import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, "/home/alpesh/chamunda_re_enterprise")

from aradhya_work_router import identify_work, is_openwebui_switch_request


class TestAradhyaRoutingAndFallback(unittest.TestCase):
    def test_required_assets_present(self):
        self.assertIsNotNone(importlib.util.find_spec("duckduckgo_search"))
        self.assertTrue(Path("/home/alpesh/.cache/vosk/vosk-model-small-en-in-0.4").exists())
        self.assertTrue(Path("/home/alpesh/.cache/vosk/vosk-model-small-hi-0.22").exists())
        self.assertTrue(
            Path("/home/alpesh/chamunda_re_enterprise/data/aradhya_offline_voice_vault/openwebui_switch.mp3").exists()
        )

    def test_identify_between_works(self):
        self.assertEqual(identify_work("Check Classic 350 engine oil capacity and service schedule")["work_id"], "chamunda_re")
        self.assertEqual(identify_work("Generate a YouTube Shorts script for trending tech")["work_id"], "youtube_agent")
        w_web = identify_work("Update retrostream.gt.tc APK links and anime4all page")
        self.assertEqual(w_web["work_id"], "web_portals")
        self.assertTrue(w_web["workspace_dir"].endswith("/retrostream"))
        self.assertEqual(identify_work("Convert website to APK with web2apk service")["work_id"], "app_builder")
        self.assertEqual(identify_work("Format KDP ebook manuscript chapters")["work_id"], "book_publishing")
        self.assertEqual(identify_work("Check openwebui service on systemd")["work_id"], "openwebui")
        self.assertEqual(identify_work("Show running processes and free RAM on laptop")["work_id"], "laptop_os_jarvis")
        self.assertTrue(is_openwebui_switch_request("switch to openwebui"))
        self.assertTrue(is_openwebui_switch_request("/openwebui"))

    def test_online_gemini_and_custom_system_prompt(self):
        from chamunda_llm_engine import get_chamunda_ai_engine
        engine = get_chamunda_ai_engine()
        res = engine.generate_ai_response(
            prompt="Say exactly OK-RETROSTREAM in one short line.",
            model_name="gemini-3.5-flash-lite",
            system_prompt="You are a concise web engineering assistant. Reply in 1 line."
        )
        self.assertTrue(res.get("used_llm"), f"Expected live Gemini response, got: {res}")
        self.assertIn("OK", res.get("reply", "").upper())

    def test_connectivity_issue_switches_to_openwebui(self):
        from aradhya_autonomous_core import get_aradhya_engine
        core = get_aradhya_engine()
        with patch.object(core, "check_internet_connection", return_value={"is_online": False, "description": "Simulated Offline"}):
            res = core.process_command("Explain how to deploy retrostream static files", preferred_model="auto")
        self.assertEqual(res.get("action_type"), "OPENWEBUI_FALLBACK")
        self.assertEqual(res.get("action_data", {}).get("work", {}).get("work_id"), "web_portals")
        self.assertIn("127.0.0.1:3000", res.get("response_en", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
