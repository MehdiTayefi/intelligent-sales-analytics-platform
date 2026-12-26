import os
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.config import Settings


class ConfigTests(unittest.TestCase):
    def test_defaults(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(Settings.from_env(), Settings())

    def test_environment_overrides(self) -> None:
        env = {
            "LOG_LEVEL": " debug ",
            "STORAGE_DIR": "data",
            "MAX_UPLOAD_BYTES": "4096",
            "UPLOAD_CHUNK_BYTES": "256",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
        self.assertEqual(settings, Settings(Path("data"), "DEBUG", 4096, 256))
        self.assertEqual(settings.max_request_bytes, 4096 + 64 * 1024)

    def test_invalid_log_level(self) -> None:
        with patch.dict(os.environ, {"LOG_LEVEL": "verbose"}, clear=True):
            with self.assertRaisesRegex(ValueError, "LOG_LEVEL"):
                Settings.from_env()

    def test_blank_storage_directory(self) -> None:
        with patch.dict(os.environ, {"STORAGE_DIR": "  "}, clear=True):
            with self.assertRaisesRegex(ValueError, "STORAGE_DIR"):
                Settings.from_env()

    def test_invalid_byte_limits_identify_the_setting(self) -> None:
        for name in ("MAX_UPLOAD_BYTES", "UPLOAD_CHUNK_BYTES"):
            for value in ("", "ten", "2.5", "0", "-1"):
                with self.subTest(name=name, value=value):
                    with patch.dict(os.environ, {name: value}, clear=True):
                        with self.assertRaisesRegex(ValueError, name):
                            Settings.from_env()
