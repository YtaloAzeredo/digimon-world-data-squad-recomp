import tempfile
import unittest
import unittest.mock
from pathlib import Path

from tools.env import configured_iso, parse_env_file, resolve_iso, write_iso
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


class WriteIsoTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.env_file = self.tmp / ".env"
        self.image = self.tmp / "jogos" / SPACED

    def saved(self):
        return configured_iso(None, {}, self.env_file)

    def lines(self):
        return self.env_file.read_text(encoding="utf-8").splitlines()

    def test_file_is_created_when_there_is_none(self):
        write_iso(self.env_file, self.image)
        self.assertEqual(self.saved(), self.image)
        self.assertEqual(len(self.lines()), 1)

    def test_empty_value_copied_from_the_example_is_filled(self):
        self.env_file.write_text("DWDS_ISO=\n")
        write_iso(self.env_file, self.image)
        self.assertEqual(self.saved(), self.image)
        self.assertEqual(len(self.lines()), 1)

    def test_line_already_there_is_replaced_in_its_place(self):
        self.env_file.write_text("# meu disco\nDWDS_ISO=/antigo.iso\nOUTRA=1\n")
        write_iso(self.env_file, self.image)
        self.assertEqual(self.saved(), self.image)
        found = self.lines()
        self.assertEqual((found[0], found[2]), ("# meu disco", "OUTRA=1"))
        self.assertEqual(len(found), 3)

    def test_line_is_added_at_the_end_when_the_variable_is_not_there(self):
        self.env_file.write_text("OUTRA=1\n# fim")
        write_iso(self.env_file, self.image)
        self.assertEqual(self.saved(), self.image)
        self.assertEqual(self.lines()[:2], ["OUTRA=1", "# fim"])
        self.assertEqual(len(self.lines()), 3)
        self.assertTrue(self.env_file.read_text(encoding="utf-8").endswith("\n"))

    def test_commented_line_is_kept_and_does_not_count_as_the_variable(self):
        self.env_file.write_text("# DWDS_ISO=/exemplo.iso\n")
        write_iso(self.env_file, self.image)
        self.assertEqual(self.lines()[0], "# DWDS_ISO=/exemplo.iso")
        self.assertEqual(self.saved(), self.image)

    def test_repeated_lines_become_one(self):
        self.env_file.write_text("DWDS_ISO=/a.iso\nOUTRA=1\n DWDS_ISO = /b.iso\n")
        write_iso(self.env_file, self.image)
        self.assertEqual(self.saved(), self.image)
        self.assertEqual(len(self.lines()), 2)
        self.assertEqual(self.lines()[1], "OUTRA=1")

    def test_path_with_spaces_quotes_and_accents_comes_back_the_same(self):
        for name in (SPACED, "edição 'do' dono.iso", 'com "aspas" no meio.iso', '"entre aspas"'):
            with self.subTest(name=name):
                image = self.tmp / "jogos de ps2" / name
                write_iso(self.env_file, image)
                self.assertEqual(self.saved(), image)

    def test_file_that_is_not_utf_8_is_an_expected_error_and_is_not_touched(self):
        content = "DWDS_ISO=/edição.iso\n".encode("latin-1")
        self.env_file.write_bytes(content)
        with self.assertRaisesRegex(DwdsError, "UTF-8"):
            self.saved()
        with self.assertRaisesRegex(DwdsError, "UTF-8"):
            write_iso(self.env_file, self.image)
        self.assertEqual(self.env_file.read_bytes(), content)

    def test_path_that_does_not_fit_in_one_line_is_refused_and_the_file_is_not_touched(self):
        self.env_file.write_text("DWDS_ISO=/antigo.iso\n")
        with self.assertRaisesRegex(DwdsError, "quebra de linha"):
            write_iso(self.env_file, self.tmp / "duas\nlinhas.iso")
        self.assertEqual(self.lines(), ["DWDS_ISO=/antigo.iso"])


if __name__ == "__main__":
    unittest.main()
