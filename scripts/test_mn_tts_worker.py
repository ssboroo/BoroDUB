import tempfile
import unittest
from pathlib import Path
from mn_tts_worker import validate, spoken_mongolian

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

    def test_rejects_other_languages(self):
        with self.assertRaises(ValueError):
            validate({"engine":"omnivoice-khalkha","lang":"en","text":"Hello"})

    def test_preserves_numeric_and_acronym_content(self):
        self.assertEqual(spoken_mongolian("2027 он"), "хоёр мянга хорин долоо он")
        self.assertEqual(spoken_mongolian("QR код"), "кью ар код")
        self.assertEqual(spoken_mongolian("149,000 ₮"), "нэг зуун дөчин ес мянган төгрөг")
        self.assertEqual(spoken_mongolian("12.5%"), "арван хоёр бүхэл тав хувь")
        self.assertEqual(spoken_mongolian("007"), "тэг тэг долоо")

if __name__ == "__main__":
    unittest.main()
