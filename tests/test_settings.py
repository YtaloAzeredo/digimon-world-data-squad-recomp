import json
import tempfile
import unittest
from pathlib import Path

from tools.run_cmd import DEFAULT_ASPECT, DEFAULT_RES
from tools.settings import Settings, from_mapping, load_settings, overridden, save_settings

CHOSEN = Settings(res=1440, aspect="21:9", fullscreen=True, volume=35)


class SettingsCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.file = Path(holder.name).resolve() / "save_data" / "settings.json"

    def stored(self, text):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(text, encoding="utf-8")
        return load_settings(self.file)


class DefaultsTest(SettingsCase):
    def test_defaults_are_the_ones_of_the_run_in_a_window_at_full_volume(self):
        self.assertEqual(Settings(), Settings(DEFAULT_RES, DEFAULT_ASPECT, False, 100))

    def test_without_the_file_the_defaults_are_used(self):
        self.assertEqual(load_settings(self.file), Settings())


class LoadTest(SettingsCase):
    def test_saved_choices_come_back(self):
        save_settings(self.file, CHOSEN)
        self.assertEqual(load_settings(self.file), CHOSEN)

    def test_saving_creates_the_folder_and_writes_the_four_fields(self):
        save_settings(self.file, CHOSEN)
        self.assertEqual(
            json.loads(self.file.read_text(encoding="utf-8")),
            {"res": 1440, "aspect": "21:9", "fullscreen": True, "volume": 35},
        )

    def test_file_that_is_not_json_gives_the_defaults(self):
        self.assertEqual(self.stored("{res: 1080"), Settings())

    def test_file_that_is_not_text_gives_the_defaults(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b"\xff\xfe\x00\x01")
        self.assertEqual(load_settings(self.file), Settings())

    def test_json_that_is_not_an_object_gives_the_defaults(self):
        for text in ("[1080]", "1080", '"1080"', "null"):
            with self.subTest(text=text):
                self.assertEqual(self.stored(text), Settings())

    def test_a_folder_in_the_place_of_the_file_gives_the_defaults(self):
        self.file.mkdir(parents=True)
        self.assertEqual(load_settings(self.file), Settings())


class FieldTest(unittest.TestCase):
    def test_missing_fields_take_their_defaults_and_the_others_are_kept(self):
        self.assertEqual(from_mapping({"volume": 20}), Settings(volume=20))

    def test_a_bad_field_goes_back_to_its_default_and_the_others_are_kept(self):
        good = {"res": 1080, "aspect": "4:3", "fullscreen": True, "volume": 60}
        bad = {
            "res": (900, "1080", True, None, 1080.5),
            "aspect": ("16:10", 43, None),
            "fullscreen": (1, "sim", None),
            "volume": (-1, 101, "80", True, None, 50.5),
        }
        for field, values in bad.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    found = from_mapping({**good, field: value})
                    expected = Settings(**{**good, field: getattr(Settings(), field)})
                    self.assertEqual(found, expected)

    def test_limits_of_the_volume_are_accepted(self):
        self.assertEqual(from_mapping({"volume": 0}).volume, 0)
        self.assertEqual(from_mapping({"volume": 100}).volume, 100)

    def test_unknown_fields_are_ignored(self):
        self.assertEqual(from_mapping({"res": 1080, "monitor": 2}), Settings(res=1080))


class OverrideTest(unittest.TestCase):
    def test_only_the_options_given_replace_the_saved_choices(self):
        self.assertEqual(overridden(CHOSEN), CHOSEN)
        self.assertEqual(
            overridden(CHOSEN, res=480, fullscreen=False),
            Settings(res=480, aspect="21:9", fullscreen=False, volume=35),
        )
        self.assertEqual(overridden(CHOSEN, volume=0).volume, 0)
        self.assertEqual(overridden(CHOSEN, aspect="4:3").aspect, "4:3")


if __name__ == "__main__":
    unittest.main()
