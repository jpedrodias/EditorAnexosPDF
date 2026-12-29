"""Verifica a instalação local do código-fonte sem aceder à rede nos testes."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import preparar


class PreparacaoTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for key, value in (("BIN", self.root), ("WHEELS", self.root / "wheels")):
            context = patch.object(preparar, key, value)
            context.start()
            self.addCleanup(context.stop)
        self.remote = "exemplo/componente-1.0.whl"
        self.data = b"componente de teste"
        source = self.root / "fonte"
        source.write_bytes(self.data)
        self.expected = preparar.digest(source)

    def test_cached_wheel_can_be_reused_offline(self):
        with patch.object(preparar, "urlopen", return_value=io.BytesIO(self.data)) as download:
            path = preparar.wheel(self.remote, self.expected)
            self.assertEqual(preparar.wheel(self.remote, self.expected), path)
            download.assert_called_once()
            self.assertEqual(path.parent, self.root / "wheels")
            self.assertEqual(path.read_bytes(), self.data)

    def test_damaged_download_never_becomes_a_wheel(self):
        with patch.object(preparar, "urlopen", return_value=io.BytesIO(b"incompleto")):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                preparar.wheel(self.remote, self.expected)
        self.assertEqual(list(preparar.WHEELS.iterdir()), [])

    def test_no_network_or_pip_when_ready(self):
        with (
            patch.object(preparar.sys, "prefix", str(self.root / "ambiente")),
            patch.object(preparar, "installed", return_value=True),
            patch.object(preparar, "urlopen") as download,
            patch.object(preparar.subprocess, "run") as process,
        ):
            preparar.prepare()
            download.assert_not_called()
            process.assert_not_called()

    def test_repair_only_missing_package(self):
        with (
            patch.object(preparar.sys, "prefix", str(self.root / "ambiente")),
            patch.object(preparar, "installed", side_effect=[True, False, True, True]),
            patch.object(preparar, "wheel", return_value="pillow.whl") as wheel,
            patch.object(preparar.subprocess, "run") as process,
        ):
            preparar.prepare()
            wheel.assert_called_once_with(*preparar.PACKAGES[1])
            command = process.call_args_list[0].args[0]
            self.assertIn("--no-index", command)
            self.assertIn("pillow.whl", command)

    def test_refuse_install_outside_managed_environment(self):
        with self.assertRaises(RuntimeError):
            preparar.prepare()

    def test_partial_installation_is_detected_from_record(self):
        with patch.object(preparar.metadata, "distribution") as distribution:
            package = distribution.return_value
            package.version = "1.0"
            package.read_text.return_value = "modulo.py,,3\nmodulo.pyc,,\n"
            package.locate_file.side_effect = lambda name: self.root / name
            self.assertFalse(preparar.installed("exemplo-1.0-py3-none-any.whl"))
            module = self.root / "modulo.py"
            module.write_bytes(b"ab")
            self.assertFalse(preparar.installed("exemplo-1.0-py3-none-any.whl"))
            module.write_bytes(b"abc")
            self.assertTrue(preparar.installed("exemplo-1.0-py3-none-any.whl"))

    def test_versions_match_windows_build(self):
        requirements = (
            (Path(__file__).resolve().parents[1] / "requirements-exe.txt")
            .read_text(encoding="utf-8")
            .lower()
            .replace("_", "-")
            .splitlines()
        )
        for remote, sha in preparar.PACKAGES:
            name, version, *_ = Path(remote).name.split("-")
            self.assertIn(f"{name.replace('_', '-')}=={version}", requirements)
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
