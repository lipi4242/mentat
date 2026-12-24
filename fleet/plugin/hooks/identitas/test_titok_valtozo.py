"""Titok-kapu, kulcs változóban (12-17): a kulcsot változóba tenni és egy parancsnak átadni szabad;
kiírni (echo, printf, cat <<<), fájlba tenni vagy egy értelmezővel kiíratni tilos.
Futtatás: python3 -I -m unittest discover -s . -p 'test_titok_valtozo.py' -q
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_titok_kapu import Base  # noqa: E402

GET = "$(scripts/get-token.sh fiok)"


class KulcsValtozoban(Base):
    def test_hasznalat_szabad(self):
        for cmd in ("GWS_TOKEN=%s gws calendar list" % GET,
                    "export GWS_TOKEN=%s" % GET,
                    "export GWS_TOKEN=%s; gws calendar list --max 5" % GET,
                    "export GWS_TOKEN=%s && gws drive ls > lista.txt" % GET,
                    "T=%s; curl -sH \"Authorization: Bearer $T\" https://x.invalid/api > out.json" % GET,
                    "echo $HOME; echo \"$PATH\"", "printf '%s\\n' \"$USER\"",
                    "N=$(wc -l < a.txt); echo $N", "echo \"lease_token mező\""):
            self.assertIsNone(self.bash(cmd), cmd)

    def test_kiiras_tilt(self):
        for cmd in ("export GWS_TOKEN=%s; echo $GWS_TOKEN" % GET,
                    "export GWS_TOKEN=%s\necho \"tok: ${GWS_TOKEN}\"" % GET,
                    "GWS_TOKEN=%s; echo ${GWS_TOKEN:0:6}" % GET,
                    "T=%s; printf '%%s' \"$T\" > /tmp/t" % GET,
                    "T=`scripts/get-token.sh fiok`; echo $T >> ~/.bashrc",
                    "T=%s; cat <<< \"$T\"" % GET,
                    "T=%s; tee /tmp/t <<< $T" % GET,
                    "T=%s; echo $T | base64" % GET,
                    "export GWS_TOKEN=%s; declare -p GWS_TOKEN" % GET,
                    "export GWS_TOKEN=%s; python3 -c 'import os; print(os.environ[\"GWS_TOKEN\"])'" % GET,
                    "export GWS_TOKEN=%s; node -e 'console.log(process.env.GWS_TOKEN)'" % GET,
                    "echo $TELEGRAM_BOT_TOKEN", "printf %s \"$OPENAI_API_KEY\"", "echo ${DB_PASSWORD}"):
            why = self.bash(cmd)
            self.assertTrue(why, cmd)
            self.assertIn("változó", why, cmd)


if __name__ == "__main__":
    unittest.main()
