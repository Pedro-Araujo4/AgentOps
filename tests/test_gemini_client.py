"""Testes locais da integração Gemini, sem chamadas externas."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from google.genai.errors import APIError

from agentops.application.config import Settings
from agentops.infrastructure.gemini_client import GeminiClient, GeminiError


class GeminiClientTests(unittest.TestCase):
    def setUp(self):
        self.adapter = patch("agentops.infrastructure.gemini_client.GoogleGenAI").start()
        self.addCleanup(patch.stopall)
        self.settings = Settings(google_api_key="test-secret", gemini_model="test-model")

    def test_configures_adapter_and_returns_text(self):
        self.adapter.return_value.complete.return_value = SimpleNamespace(text=" OK ")
        client = GeminiClient(self.settings)
        self.assertEqual(client.complete("hello", max_output_tokens=20), "OK")
        self.assertEqual(self.adapter.call_args.kwargs["model"], "test-model")
        self.assertEqual(self.adapter.call_args.kwargs["api_key"], "test-secret")
        self.assertEqual(self.adapter.call_args.kwargs["max_retries"], 0)
        self.adapter.return_value.complete.assert_called_once_with(
            "hello", generation_config={"max_output_tokens": 20}
        )

    def test_maps_api_failures_without_external_details(self):
        for code, message in ((401, "Acesso negado"), (403, "Acesso negado"),
                              (429, "Limite"), (404, "Modelo"), (503, "indisponível"),
                              (400, "recusou")):
            with self.subTest(code=code):
                error = APIError(code, {"error": {"message": "test-secret"}})
                self.adapter.return_value.complete.side_effect = error
                with self.assertRaisesRegex(GeminiError, message) as caught:
                    GeminiClient(self.settings).complete("hello")
                self.assertNotIn("test-secret", str(caught.exception))

    def test_initialization_failure_is_translated(self):
        self.adapter.side_effect = OSError("test-secret")
        with self.assertRaises(GeminiError) as caught:
            GeminiClient(self.settings)
        self.assertNotIn("test-secret", str(caught.exception))

    def test_invalid_key_reported_as_bad_request(self):
        self.adapter.side_effect = APIError(400, {
            "error": {"details": [{"reason": "API_KEY_INVALID"}], "message": "test-secret"}
        })
        with self.assertRaisesRegex(GeminiError, "Acesso negado") as caught:
            GeminiClient(self.settings)
        self.assertNotIn("test-secret", str(caught.exception))

    def test_empty_response_and_invalid_input(self):
        self.adapter.return_value.complete.return_value = SimpleNamespace(text="  ")
        client = GeminiClient(self.settings)
        with self.assertRaisesRegex(GeminiError, "vazia"):
            client.complete("hello")
        with self.assertRaises(ValueError):
            client.complete(" ")
        with self.assertRaises(ValueError):
            client.complete("hello", max_output_tokens=0)

    def test_settings_repr_omits_key(self):
        self.assertNotIn("test-secret", repr(self.settings))
