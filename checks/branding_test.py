#!/usr/bin/env python3
"""Check consistent user-approved Lunar Wolf branding for all build variants."""
import hashlib
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve()
APP = ROOT / "app/src"
MAIN = APP / "main"
ANDROID = "{http://schemas.android.com/apk/res/android}"

class BrandingTest(unittest.TestCase):
    def test_exact_approved_wolf_asset(self):
        logo = MAIN / "res/drawable-xxxhdpi/ic_launcher_foreground.png"
        self.assertEqual(hashlib.sha256(logo.read_bytes()).hexdigest(), "eeb4456a6ea661b91ef75eeae4ce52023427123867fa761e19252a61a8c995cf")
        self.assertEqual(list(APP.glob("*/res/drawable*/ic_launcher_foreground.*")), [logo])

    def test_both_headers_use_canonical_wolf(self):
        more = MAIN / "java/eu/kanade/presentation/more"
        for name in ("LogoHeader.kt", "MoreScreen.kt"):
            source = (more / name).read_text()
            self.assertIn("painterResource(R.drawable.ic_launcher_foreground)", source)
            self.assertNotIn("painterResource(R.drawable.ic_ani)", source)
        self.assertIn("LogoHeader()", (more / "settings/screen/about/AboutScreen.kt").read_text())

    def test_legacy_alias_and_launcher(self):
        self.assertEqual(list(APP.glob("*/res/drawable*/ic_ani.*")), [])
        root = ET.parse(MAIN / "res/values/nimivue_brand.xml").getroot()
        alias = root.find("item[@type='drawable'][@name='ic_ani']")
        self.assertIsNotNone(alias)
        self.assertEqual(alias.text, "@drawable/ic_launcher_foreground")
        for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
            config = ET.parse(MAIN / "res/mipmap" / name).getroot()
            self.assertEqual(config.find("foreground").get(ANDROID + "drawable"), "@drawable/ic_launcher_foreground")
            self.assertEqual(config.find("background").get(ANDROID + "drawable"), "@android:color/black")

if __name__ == "__main__":
    unittest.main()
