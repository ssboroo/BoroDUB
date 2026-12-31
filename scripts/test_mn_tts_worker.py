import tempfile
import unittest
from pathlib import Path
from mn_tts_worker import validate

class RequestValidation(unittest.TestCase):
    def test_fixed_voice_does_not_need_reference(self):
        self.assertEqual(validate({"engine":"omnivoice-khalkha","lang":"mn","text":"Сайн байна уу?"}), "Сайн байна уу?")

    def test_clone_requires_permission(self):
        for engine in ("omnivoice", "kitten-mn"):
            with self.assertRaisesRegex(ValueError, "permission"):
                validate({"engine":engine,"lang":"mn","text":"Сайн байна уу?"})

    def test_permitted_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp) / "sample.wav"
            ref.touch()
            self.assertEqual(validate({"engine":"kitten-mn","lang":"mn","text":"Сайн уу?", "consent":True,"ref_audio":str(ref)}), "Сайн уу?")

    def test_rejects_other_languages_and_unsupported_text(self):
        for lang, text in [("en","Hello"),("mn","2027 он"),("mn","QR код")]:
            with self.assertRaises(ValueError):
                validate({"engine":"omnivoice-khalkha","lang":lang,"text":text})

if __name__ == "__main__":
    unittest.main()
