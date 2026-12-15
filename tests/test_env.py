import tempfile
import unittest
import unittest.mock
from pathlib import Path

from tools.env import parse_env_file, resolve_iso
from tools.errors import DwdsError

SPACED = "Digimon World - Data Squad.iso"


class ParseEnvFileTest(unittest.TestCase):
    def test_parse_ignores_comments_and_blank_lines(self):
        self.assertEqual(parse_env_file("# x\n\nDWDS_ISO=/a/b.iso\n"), {"DWDS_ISO": "/a/b.iso"})

    def test_parse_keeps_spaces_in_unquoted_value(self):
        parsed = parse_env_file(f"DWDS_ISO=/a/{SPACED}\n")
        self.assertEqual(parsed["DWDS_ISO"], f"/a/{SPACED}")

    def test_parse_strips_matching_quotes(self):
        self.assertEqual(parse_env_file('DWDS_ISO="/a/b c.iso"\n')["DWDS_ISO"], "/a/b c.iso")
        self.assertEqual(parse_env_file("DWDS_ISO='/a/b c.iso'\n")["DWDS_ISO"], "/a/b c.iso")

    def test_parse_trims_spaces_around_key_and_value(self):
        self.assertEqual(parse_env_file("  DWDS_ISO = /a/b.iso  \r\n"), {"DWDS_ISO": "/a/b.iso"})

    def test_parse_keeps_empty_value_and_skips_lines_without_equals(self):
        self.assertEqual(parse_env_file("DWDS_ISO=\nsolto\n"), {"DWDS_ISO": ""})


class ResolveIsoTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.env_file = self.tmp / ".env"

    def image(self, folder):
        path = self.tmp / folder / SPACED
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        return path

    def test_cli_value_wins_over_environ_and_file(self):
        cli, env, dotenv = self.image("cli"), self.image("env"), self.image("dotenv")
        self.env_file.write_text(f"DWDS_ISO={dotenv}\n")
        self.assertEqual(resolve_iso(str(cli), {"DWDS_ISO": str(env)}, self.env_file), cli)

    def test_environ_wins_over_file(self):
        env, dotenv = self.image("env"), self.image("dotenv")
        self.env_file.write_text(f"DWDS_ISO={dotenv}\n")
        self.assertEqual(resolve_iso(None, {"DWDS_ISO": str(env)}, self.env_file), env)

    def test_file_is_used_when_nothing_else(self):
        dotenv = self.image("dotenv")
        self.env_file.write_text(f"DWDS_ISO={dotenv}\n")
        self.assertEqual(resolve_iso(None, {}, self.env_file), dotenv)

    def test_relative_path_in_file_is_relative_to_the_file(self):
        dotenv = self.image("fora")
        self.env_file.write_text(f"DWDS_ISO=fora/{SPACED}\n")
        self.assertEqual(resolve_iso(None, {}, self.env_file), dotenv)

    def test_empty_values_count_as_not_configured(self):
        dotenv = self.image("dotenv")
        self.env_file.write_text(f"DWDS_ISO={dotenv}\n")
        self.assertEqual(resolve_iso("", {"DWDS_ISO": ""}, self.env_file), dotenv)

    def test_nothing_configured_raises(self):
        with self.assertRaisesRegex(DwdsError, "--iso.*DWDS_ISO"):
            resolve_iso(None, {}, self.env_file)

    def test_empty_value_in_file_raises_as_not_configured(self):
        self.env_file.write_text("DWDS_ISO=\n")
        with self.assertRaisesRegex(DwdsError, "--iso.*DWDS_ISO"):
            resolve_iso(None, {}, self.env_file)

    def test_missing_image_raises_with_path(self):
        with self.assertRaisesRegex(DwdsError, "não encontrada.*sumiu.iso"):
            resolve_iso(str(self.tmp / "sumiu.iso"), {}, self.env_file)

    def test_folder_instead_of_image_raises(self):
        with self.assertRaisesRegex(DwdsError, "não encontrada"):
            resolve_iso(str(self.tmp), {}, self.env_file)

    def test_home_is_expanded(self):
        image = self.image("casa")
        with unittest.mock.patch.dict("os.environ", {"HOME": str(self.tmp)}):
            self.assertEqual(resolve_iso(f"~/casa/{SPACED}", {}, self.env_file), image)


if __name__ == "__main__":
    unittest.main()
