"""Testes do carregamento central de configurações."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentops.application.config import ConfigurationError, Settings, load_settings


class LoadSettingsTests(unittest.TestCase):
    def test_loads_api_key_from_dotenv_file(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("GOOGLE_API_KEY=dotenv-key\n", encoding="utf-8")
            with patch.dict("os.environ", {}, clear=True):
                settings = load_settings(env_file=env_file)

        self.assertEqual(settings, Settings(google_api_key="dotenv-key"))

    def test_process_environment_overrides_dotenv_file(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("GOOGLE_API_KEY=dotenv-key\n", encoding="utf-8")

            settings = load_settings(
                env_file=env_file,
                environ={"GOOGLE_API_KEY": "process-key"},
            )

        self.assertEqual(settings.google_api_key, "process-key")

    def test_missing_or_blank_api_key_has_clear_error(self):
        for contents in ("", "GOOGLE_API_KEY=", "GOOGLE_API_KEY=   "):
            with self.subTest(contents=contents), tempfile.TemporaryDirectory() as directory:
                env_file = Path(directory) / ".env"
                env_file.write_text(contents, encoding="utf-8")

                with self.assertRaisesRegex(ConfigurationError, "GOOGLE_API_KEY"):
                    load_settings(env_file=env_file, environ={})

    def test_error_does_not_expose_secret(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("", encoding="utf-8")
            secret = "should-not-appear"

            with self.assertRaises(ConfigurationError) as error:
                load_settings(
                    env_file=env_file,
                    environ={"OTHER_SECRET": secret},
                )

        self.assertNotIn(secret, str(error.exception))

    def test_strips_surrounding_whitespace_from_api_key(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("", encoding="utf-8")

            settings = load_settings(
                env_file=env_file,
                environ={"GOOGLE_API_KEY": "  process-key  "},
            )

        self.assertEqual(settings.google_api_key, "process-key")


if __name__ == "__main__":
    unittest.main()
