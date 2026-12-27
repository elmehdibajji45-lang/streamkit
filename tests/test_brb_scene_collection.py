import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from streamkit.cli import main as cli_main
from streamkit.obs import brb_scene_collection


class BrbSceneCollectionTests(unittest.TestCase):
    def test_scene_items_are_stored_in_settings_items(self):
        col = brb_scene_collection(text="BRB", image_path="C:/overlay.png")
        live, brb = col["sources"][0], col["sources"][1]
        self.assertEqual(live["settings"]["items"], [])
        self.assertNotIn("items", brb)
        items = brb["settings"]["items"]
        self.assertEqual([i["sourceName"] for i in items], ["BRB Text", "BRB Image"])
        self.assertEqual([i["id"] for i in items], [1, 2])
        self.assertEqual(brb["settings"]["id_counter"], 3)
        for item in items:
            self.assertTrue(item["visible"])
            self.assertEqual(item["pos"], {"x": 0.0, "y": 0.0})
            self.assertEqual(item["scale"], {"x": 1.0, "y": 1.0})
            self.assertEqual(item["rot"], 0.0)

    def test_image_only_collection(self):
        col = brb_scene_collection(text="", image_path="C:/overlay.png")
        brb = col["sources"][1]
        items = brb["settings"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["sourceName"], "BRB Image")
        self.assertEqual(items[0]["id"], 1)
        self.assertEqual([s["name"] for s in col["sources"]], ["Live", "BRB", "BRB Image"])

    def test_custom_text_source_id_for_macos_and_linux(self):
        col = brb_scene_collection(text="BRB", text_source_id="text_ft2_source_v2")
        text_source = [s for s in col["sources"] if s["name"] == "BRB Text"][0]
        self.assertEqual(text_source["id"], "text_ft2_source_v2")


class BrbSceneCollectionValidationTests(unittest.TestCase):
    def test_empty_live_scene_raises_value_error(self):
        """live_scene must not be empty or whitespace-only."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="", brb_scene="BRB")
        self.assertIn("must not be empty", str(ctx.exception))

    def test_whitespace_live_scene_raises_value_error(self):
        """live_scene must not be whitespace-only."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="   ", brb_scene="BRB")
        self.assertIn("must not be empty", str(ctx.exception))

    def test_empty_brb_scene_raises_value_error(self):
        """brb_scene must not be empty or whitespace-only."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="Live", brb_scene="")
        self.assertIn("must not be empty", str(ctx.exception))

    def test_whitespace_brb_scene_raises_value_error(self):
        """brb_scene must not be whitespace-only."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="Live", brb_scene="   ")
        self.assertIn("must not be empty", str(ctx.exception))

    def test_identical_live_and_brb_scene_raises_value_error(self):
        """live_scene and brb_scene must have different names."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="BRB", brb_scene="BRB")
        self.assertIn("must have different", str(ctx.exception))

    def test_live_scene_collides_with_brb_text_raises_value_error(self):
        """live_scene must not collide with BRB Text source name."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="BRB Text", brb_scene="BRB")
        self.assertIn("BRB source", str(ctx.exception))

    def test_brb_scene_collides_with_brb_text_raises_value_error(self):
        """brb_scene must not collide with BRB Text source name."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", live_scene="Live", brb_scene="BRB Text")
        self.assertIn("BRB source", str(ctx.exception))

    def test_live_scene_collides_with_brb_image_raises_value_error(self):
        """live_scene must not collide with BRB Image source name."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", image_path="test.png", live_scene="BRB Image", brb_scene="BRB")
        self.assertIn("BRB source", str(ctx.exception))

    def test_brb_scene_collides_with_brb_image_raises_value_error(self):
        """brb_scene must not collide with BRB Image source name."""
        with self.assertRaises(ValueError) as ctx:
            brb_scene_collection(text="BRB", image_path="test.png", live_scene="Live", brb_scene="BRB Image")
        self.assertIn("BRB source", str(ctx.exception))

    def test_only_emitted_source_names_are_reserved(self):
        for field in ("live_scene", "brb_scene"):
            for text, image, free_name, source_name in (
                ("Back soon", None, "BRB Image", "BRB Text"),
                ("", "test.png", "BRB Text", "BRB Image"),
                ("   ", "test.png", "BRB Text", "BRB Image"),
            ):
                with self.subTest(field=field, text=text, image=image):
                    collection = brb_scene_collection(text=text, image_path=image, **{field: free_name})
                    sources = collection["sources"]
                    self.assertEqual(len({source["name"] for source in sources}), 3)
                    self.assertEqual(sources[2]["name"], source_name)
                    self.assertEqual(
                        [item["sourceName"] for item in sources[1]["settings"]["items"]],
                        [source_name],
                    )


class BrbCliTextSourceTests(unittest.TestCase):
    def _run_brb(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = cli_main(["brb", *argv])
            except SystemExit as exc:
                code = int(exc.code) if isinstance(exc.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def test_cli_defaults_to_windows_text_source(self):
        code, stdout, _ = self._run_brb("--text", "Back soon")
        self.assertEqual(code, 0)
        col = json.loads(stdout)
        text_src = [s for s in col["sources"] if s["name"] == "BRB Text"][0]
        self.assertEqual(text_src["id"], "text_gdiplus_v2")

    def test_cli_supports_text_ft2_source_v2(self):
        code, stdout, _ = self._run_brb("--text", "Back soon", "--text-source", "text_ft2_source_v2")
        self.assertEqual(code, 0)
        col = json.loads(stdout)
        text_src = [s for s in col["sources"] if s["name"] == "BRB Text"][0]
        self.assertEqual(text_src["id"], "text_ft2_source_v2")

    def test_cli_rejects_invalid_text_source(self):
        code, _, stderr = self._run_brb("--text-source", "invalid_source")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", stderr)

    def test_cli_image_only_still_works(self):
        code, stdout, _ = self._run_brb("--text", "", "--image", "C:/overlay.png", "--text-source", "text_ft2_source_v2")
        self.assertEqual(code, 0)
        col = json.loads(stdout)
        self.assertEqual([s["name"] for s in col["sources"]], ["Live", "BRB", "BRB Image"])


if __name__ == "__main__":
    unittest.main()
