"""The host revision belongs to the lab, never to plugin admission."""
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import verify


class RevisionTests(unittest.TestCase):
    def test_default_tests_the_selected_checkout_even_for_a_future_revision(self):
        sha = "c" * 40
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=sha + "\n")) as run:
            self.assertEqual(verify.resolve_commit(Path("/core"), None), sha)
            self.assertEqual(run.call_args.args[0][-1], "HEAD^{commit}")
            self.assertEqual(run.call_args.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")

    def test_explicit_sha_requires_a_real_exact_commit(self):
        sha = "d" * 40
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=sha + "\n")) as run:
            for value in ("main", "", "abcd", "--all", sha + "0", "z" * 40):
                with self.assertRaises(ValueError):
                    verify.resolve_commit(Path("/core"), value)
            run.assert_not_called()
            self.assertEqual(verify.resolve_commit(Path("/core"), sha), sha)
            with self.assertRaises(ValueError):
                verify.resolve_commit(Path("/core"), "c" * 40)
