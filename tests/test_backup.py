import os
import unittest
from unittest.mock import patch

import backup


class BackupEndpointTests(unittest.TestCase):
    remote = {
        "R2_BUCKET": "test-bucket",
        "R2_ACCESS_KEY_ID": "test-key",
        "R2_SECRET_ACCESS_KEY": "test-secret",
    }

    def test_rejects_invalid_endpoints(self):
        for endpoint in ("http://r2.example.invalid", "https:///missing-host", "https://["):
            remote = {**self.remote, "R2_ENDPOINT": endpoint}
            with self.subTest(endpoint=endpoint), patch.dict(os.environ, remote, clear=True):
                with self.assertRaisesRegex(SystemExit, "R2_ENDPOINT must be an HTTPS URL"):
                    backup.r2_environment()

    def test_accepts_https_endpoint(self):
        remote = {**self.remote, "R2_ENDPOINT": "https://account.r2.cloudflarestorage.com"}
        with patch.dict(os.environ, remote, clear=True):
            self.assertEqual(backup.r2_environment(), remote)
