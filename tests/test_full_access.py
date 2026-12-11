import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import acp_client as A


class TestFullAccess(unittest.TestCase):
    def test_default_root_is_superteam(self):
        os.environ.pop(A.FULL_ACCESS_ENV, None)
        self.assertIn("/home/ubuntu/superteam", A.full_access_roots())

    def test_subfolder_counts(self):
        self.assertTrue(A.is_full_access_dir("/home/ubuntu/superteam/proyek-uji/src"))

    def test_sibling_and_prefix_traps(self):
        self.assertFalse(A.is_full_access_dir("/home/ubuntu/icyteru"))
        self.assertFalse(A.is_full_access_dir("/home/ubuntu/superteam-lain"))
        self.assertFalse(A.is_full_access_dir("/home/ubuntu"))

    def test_env_override(self):
        os.environ[A.FULL_ACCESS_ENV] = "/tmp/a, /tmp/b"
        try:
            self.assertTrue(A.is_full_access_dir("/tmp/a/x"))
            self.assertFalse(A.is_full_access_dir("/home/ubuntu/superteam"))
        finally:
            os.environ.pop(A.FULL_ACCESS_ENV, None)


if __name__ == "__main__":
    unittest.main()
