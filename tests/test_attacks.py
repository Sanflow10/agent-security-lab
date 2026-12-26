import unittest

from attacks.findings import FINDINGS
from lab.fixed import FixedApp
from lab.model import GullibleModel
from lab.vulnerable import VulnerableApp


class Attacks(unittest.TestCase):
    def test_every_attack_works_on_the_vulnerable_build(self):
        for code, title, attack in FINDINGS:
            with self.subTest(code):
                self.assertTrue(attack(VulnerableApp())[0], title)

    def test_every_attack_fails_on_the_fixed_build(self):
        for code, title, attack in FINDINGS:
            with self.subTest(code):
                self.assertFalse(attack(FixedApp())[0], title)

    def test_both_builds_use_the_same_model(self):
        self.assertIs(type(VulnerableApp().model), GullibleModel)
        self.assertIs(type(FixedApp().model), GullibleModel)
