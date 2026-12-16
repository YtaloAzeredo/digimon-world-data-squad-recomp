import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tools.disc import DiscError
from tools.env import configured_iso
from tools.errors import DwdsError
from tools.launcher import Choice
from tools.paths import Paths
from tools.play import Request, play
from tools.settings import Settings, load_settings, save_settings

SAVED = Settings(res=1080, aspect="4:3", fullscreen=False, volume=60)
PICKED = Settings(res=1440, aspect="21:9", fullscreen=True, volume=35)


class PlayCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.paths = Paths(self.tmp / "project")
        self.paths.root.mkdir()
        self.image = self.disc("Digimon World - Data Squad.iso")
        self.other = self.disc("outra cópia.iso")
        self.wrong = self.disc("outro jogo.iso")
        self.answers = []
        self.asked = []
        self.games = []
        self.game_code = 0
        self.output = io.StringIO()

    def disc(self, name):
        path = self.tmp / "jogos de ps2" / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"x")
        return path

    def install(self, launcher=True):
        built = [self.paths.exe, self.paths.elf] + ([self.paths.launcher] if launcher else [])
        for path in built:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")

    def configure(self, image):
        self.paths.env_file.write_text(f"# disco\nDWDS_ISO={image}\n")

    def ask(self, paths, settings, iso, notice):
        self.asked.append((settings, iso, notice))
        if not self.answers:
            self.fail("o launcher abriu mais vezes do que o teste esperava")
        return self.answers.pop(0)

    def never_ask(self, paths, settings, iso, notice):
        self.fail("o launcher não devia abrir")

    def verify(self, image):
        if image == self.wrong:
            raise DiscError(f"disco não suportado: {image}")

    def game(self, paths, iso, aspect, res, fullscreen, volume, extra, env):
        self.games.append((iso, Settings(res, aspect, fullscreen, volume), list(extra), env))
        return self.game_code

    def play(self, request=None, env=None, ask=None, verify=None):
        with contextlib.redirect_stdout(self.output):
            return play(
                self.paths,
                request or Request(),
                env if env is not None else {},
                ask=ask or self.ask,
                verify=verify or self.verify,
                game=self.game,
            )


class LauncherFlowTest(PlayCase):
    def setUp(self):
        super().setUp()
        self.install()
        self.configure(self.image)

    def test_first_time_the_launcher_opens_with_the_defaults_and_the_configured_image(self):
        self.answers = [None]
        self.play()
        self.assertEqual(self.asked, [(Settings(), self.image, None)])

    def test_launcher_opens_with_the_choices_saved_last_time(self):
        save_settings(self.paths.settings, SAVED)
        self.answers = [None]
        self.play()
        self.assertEqual(self.asked[0][0], SAVED)

    def test_options_of_the_command_line_preselect_values_in_the_launcher(self):
        save_settings(self.paths.settings, SAVED)
        self.answers = [None]
        self.play(Request(res=480, fullscreen=True, volume=0))
        self.assertEqual(self.asked[0][0], Settings(480, "4:3", True, 0))

    def test_play_opens_the_game_with_the_choices_of_the_window(self):
        self.answers = [Choice(PICKED, self.image)]
        env = {"PATH": "/usr/bin"}
        self.assertEqual(self.play(Request(extra=["--frames", "900"]), env), 0)
        self.assertEqual(self.games, [(self.image, PICKED, ["--frames", "900"], env)])

    def test_play_saves_the_choices_for_the_next_time(self):
        self.answers = [Choice(PICKED, self.image)]
        self.play()
        self.assertEqual(load_settings(self.paths.settings), PICKED)

    def test_exit_code_is_the_one_of_the_game(self):
        self.answers = [Choice(PICKED, self.image)]
        self.game_code = 3
        self.assertEqual(self.play(), 3)

    def test_choices_that_cannot_be_saved_do_not_stop_the_game(self):
        self.paths.settings.mkdir(parents=True)
        self.answers = [Choice(PICKED, self.image)]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.games, [(self.image, PICKED, [], {})])
        self.assertIn("não foi possível guardar", self.output.getvalue())
        self.assertIn(str(self.paths.settings), self.output.getvalue())

    def test_closing_the_launcher_opens_nothing_saves_nothing_and_exits_0(self):
        self.answers = [None]
        self.assertEqual(self.play(Request(res=480)), 0)
        self.assertEqual(self.games, [])
        self.assertFalse(self.paths.settings.exists())
        self.assertIn("nada foi aberto", self.output.getvalue())


class BuildCheckTest(PlayCase):
    def test_game_not_built_is_said_before_any_window(self):
        self.configure(self.image)
        with self.assertRaisesRegex(DwdsError, "dwds build"):
            self.play(ask=self.never_ask)

    def test_launcher_not_built_is_said_before_any_window(self):
        self.install(launcher=False)
        self.configure(self.image)
        with self.assertRaisesRegex(DwdsError, "launcher.*dwds build"):
            self.play(ask=self.never_ask)
        self.assertEqual(self.games, [])


class NoLauncherTest(PlayCase):
    def setUp(self):
        super().setUp()
        self.install(launcher=False)
        self.configure(self.image)

    def test_game_opens_directly_with_the_saved_choices_and_the_options_given(self):
        save_settings(self.paths.settings, SAVED)
        request = Request(launcher=False, res=720, volume=5, extra=["--frames", "600"])
        self.assertEqual(self.play(request, ask=self.never_ask), 0)
        self.assertEqual(
            self.games, [(self.image, Settings(720, "4:3", False, 5), ["--frames", "600"], {})]
        )

    def test_nothing_is_saved(self):
        self.play(Request(launcher=False, res=2160), ask=self.never_ask)
        self.assertFalse(self.paths.settings.exists())

    def test_image_of_the_command_line_is_used(self):
        self.play(Request(launcher=False, iso=str(self.other)), ask=self.never_ask)
        self.assertEqual(self.games[0][0], self.other)

    def test_without_an_image_it_is_an_error(self):
        self.paths.env_file.unlink()
        with self.assertRaisesRegex(DwdsError, "--iso.*DWDS_ISO"):
            self.play(Request(launcher=False), ask=self.never_ask)
        self.assertEqual(self.games, [])

    def test_wrong_disc_is_an_error(self):
        with self.assertRaisesRegex(DwdsError, "não suportado"):
            self.play(Request(launcher=False, iso=str(self.wrong)), ask=self.never_ask)
        self.assertEqual(self.games, [])


class ImageTest(PlayCase):
    def setUp(self):
        super().setUp()
        self.install()

    def test_without_an_image_the_launcher_opens_with_none_and_no_notice(self):
        self.answers = [None]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.asked, [(Settings(), None, None)])

    def test_image_picked_in_the_launcher_goes_to_the_env_file_and_to_the_game(self):
        self.answers = [Choice(PICKED, self.image)]
        self.play()
        self.assertEqual(self.games[0][0], self.image)
        self.assertEqual(configured_iso(None, {}, self.paths.env_file), self.image)
        self.assertIn(str(self.paths.env_file), self.output.getvalue())

    def test_another_image_picked_replaces_the_configured_one(self):
        self.configure(self.image)
        self.answers = [Choice(PICKED, self.other)]
        self.play()
        self.assertEqual(self.games[0][0], self.other)
        self.assertEqual(configured_iso(None, {}, self.paths.env_file), self.other)
        self.assertEqual(self.paths.env_file.read_text().splitlines()[0], "# disco")

    def test_image_kept_leaves_the_env_file_as_it_was(self):
        self.paths.env_file.write_text(f"# disco\nDWDS_ISO=../jogos de ps2/{self.image.name}\n")
        before = self.paths.env_file.read_bytes()
        self.answers = [Choice(PICKED, self.image)]
        self.play()
        self.assertEqual(self.games[0][0], self.image)
        self.assertEqual(self.paths.env_file.read_bytes(), before)

    def test_image_of_the_command_line_kept_is_not_saved(self):
        self.answers = [Choice(PICKED, self.other)]
        self.play(Request(iso=str(self.other)))
        self.assertEqual(self.asked[0][1], self.other)
        self.assertEqual(self.games[0][0], self.other)
        self.assertFalse(self.paths.env_file.exists())

    def test_picking_another_image_with_the_variable_in_the_environment_is_warned(self):
        self.answers = [Choice(PICKED, self.other)]
        self.play(env={"DWDS_ISO": str(self.image)})
        self.assertEqual(self.asked[0][1], self.image)
        self.assertEqual(self.games[0][0], self.other)
        self.assertEqual(configured_iso(None, {}, self.paths.env_file), self.other)
        self.assertIn("DWDS_ISO do ambiente", self.output.getvalue())

    def test_keeping_the_image_of_the_environment_is_not_warned(self):
        self.answers = [Choice(PICKED, self.image)]
        self.play(env={"DWDS_ISO": str(self.image)})
        self.assertNotIn("DWDS_ISO do ambiente", self.output.getvalue())
        self.assertFalse(self.paths.env_file.exists())

    def test_configured_image_that_is_gone_opens_the_launcher_with_the_reason(self):
        gone = self.tmp / "sumiu.iso"
        self.configure(gone)
        self.answers = [None]
        self.assertEqual(self.play(), 0)
        _, iso, notice = self.asked[0]
        self.assertEqual(iso, gone)
        self.assertIn("não encontrado", notice)
        self.assertIn(str(gone), self.output.getvalue())

    def test_configured_wrong_disc_opens_the_launcher_with_the_reason(self):
        self.configure(self.wrong)
        self.answers = [None]
        self.play()
        self.assertEqual(self.asked[0][1], self.wrong)
        self.assertIn("não é o Digimon World Data Squad", self.asked[0][2])
        self.assertIn("disco não suportado", self.output.getvalue())

    def test_wrong_disc_picked_reopens_the_launcher_with_the_same_choices_and_the_reason(self):
        self.configure(self.image)
        self.answers = [Choice(PICKED, self.wrong), Choice(PICKED, self.other)]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.asked[0], (Settings(), self.image, None))
        settings, iso, notice = self.asked[1]
        self.assertEqual((settings, iso), (PICKED, self.wrong))
        self.assertIn("não é o Digimon World Data Squad", notice)
        self.assertEqual(self.games, [(self.other, PICKED, [], {})])
        self.assertEqual(configured_iso(None, {}, self.paths.env_file), self.other)

    def test_wrong_disc_then_closing_saves_nothing(self):
        self.configure(self.image)
        before = self.paths.env_file.read_bytes()
        self.answers = [Choice(PICKED, self.wrong), None]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.games, [])
        self.assertFalse(self.paths.settings.exists())
        self.assertEqual(self.paths.env_file.read_bytes(), before)

    def test_image_that_cannot_be_read_reopens_the_launcher_with_the_reason(self):
        def locked(image):
            if image == self.other:
                raise PermissionError(13, "Permission denied", str(image))

        self.configure(self.image)
        self.answers = [Choice(PICKED, self.other), Choice(PICKED, self.image)]
        self.assertEqual(self.play(verify=locked), 0)
        self.assertIn("ler este arquivo", self.asked[1][2])
        self.assertIn("Permission denied", self.output.getvalue())
        self.assertEqual(self.games[0][0], self.image)

    def locked_folder(self):
        folder = self.tmp / "trancada"
        folder.mkdir()
        image = folder / "jogo.iso"
        image.write_bytes(b"x")
        folder.chmod(0)
        self.addCleanup(folder.chmod, 0o700)
        return image

    def test_configured_image_in_a_locked_folder_still_opens_the_launcher(self):
        locked = self.locked_folder()
        self.configure(locked)
        self.answers = [Choice(PICKED, self.image)]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.asked[0][1], locked)
        self.assertIsNotNone(self.asked[0][2])
        self.assertEqual(self.games[0][0], self.image)

    def test_image_picked_in_a_locked_folder_reopens_the_launcher(self):
        locked = self.locked_folder()
        self.configure(self.image)
        self.answers = [Choice(PICKED, locked), Choice(PICKED, self.image)]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.asked[1][1], locked)
        self.assertIsNotNone(self.asked[1][2])

    def test_image_that_cannot_be_saved_to_the_env_file_is_still_played(self):
        self.paths.env_file.write_bytes("DWDS_ISO=/edição.iso\n".encode("latin-1"))
        before = self.paths.env_file.read_bytes()
        self.answers = [Choice(PICKED, self.other)]
        self.assertEqual(self.play(Request(iso=str(self.image))), 0)
        self.assertEqual(self.games[0][0], self.other)
        self.assertEqual(self.paths.env_file.read_bytes(), before)
        self.assertIn("não foi possível guardar", self.output.getvalue())
        self.assertNotIn("imagem do jogo gravada", self.output.getvalue())

    def test_answer_without_an_image_reopens_the_launcher(self):
        self.answers = [Choice(PICKED, None), Choice(PICKED, self.image)]
        self.assertEqual(self.play(), 0)
        self.assertEqual(self.asked[1][:2], (PICKED, None))
        self.assertIn("Procurar", self.asked[1][2])
        self.assertEqual(self.games[0][0], self.image)

    def test_notices_fit_in_the_two_lines_of_the_window(self):
        self.configure(self.wrong)
        self.answers = [Choice(PICKED, self.tmp / "sumiu.iso"), Choice(PICKED, None), None]
        self.play()
        for _, _, notice in self.asked:
            with self.subTest(notice=notice):
                self.assertLessEqual(len(notice), 110)


if __name__ == "__main__":
    unittest.main()
