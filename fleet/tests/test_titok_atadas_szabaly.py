"""11-21: egy ágens új API-kulcsot adott ki az egyik gépen, és chatben küldte át a fogadó ágensnek.
A titok-kapu megfogta, de a kulcs már az átiratban volt, rotálni kellett. A szabály a KIADÁS
pillanatára is szól: a kiadó parancs kimenete egyenesen a `fleet secrets put` csövébe megy (az érték
csak stdin-ről jön), soha a képernyőre, a chatbe vagy üzenetbe; a címzett csak a nevet és a helyet kapja."""
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import unittest

from fleet import TEMPLATES_DIR

RULES = (TEMPLATES_DIR / "rules" / "fleet.md.tmpl").read_text(encoding="utf-8")


class TitokAtadasSzabaly(unittest.TestCase):
    def test_a_kiadas_kimenete_egyenesen_a_put_csobe_megy(self):
        flat = " ".join(RULES.split())
        for must in ("Titok értéke soha nem megy chatbe vagy üzenetbe",
                     "<kiadó parancs> 2>/dev/null | jq -r .token | ssh <box> 'fleet secrets put --name <KULCS> --to <ágens> --approval <id>'",
                     "soha a képernyőre",
                     "csak a kulcs nevét és helyét",
                     "soha nem futtatod újra cső nélkül", "visszavonod, és újra kiadod a csőbe",
                     "csak env-hivatkozással",
                     "ami már átiratba került, azt csak a rotáció védi"):
            self.assertIn(must, flat)


if __name__ == "__main__":
    unittest.main()
