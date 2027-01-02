"""Mit tarthat meg a launcher az örökölt környezetből: a gépét igen, más ágensét nem.

A boxon egy tmux-szerver fut, és annak a környezete azé az ágensé, amelyik elsőként indult.
A launcher ezért mindent töröl, ami nincs ezen a listán, és utána tölti be az ágens saját
env-fájljait. A lista nevek pontos egyezése (`grep -vxE`), titkot hordozó név nem kerülhet rá.
"""
from __future__ import annotations

_NAMES = (
    "HOME", "USER", "LOGNAME", "SHELL", "PATH", "PWD", "LANG", "LANGUAGE", "LC_[A-Z]+", "TZ",
    "TERM", "COLORTERM", "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "TMUX", "TMUX_PANE", "TMUX_TMPDIR", "TMPDIR",
    "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
    "(HTTPS?|ALL|NO)_PROXY", "(https?|all|no)_proxy", "SSL_CERT_(FILE|DIR)", "NODE_EXTRA_CA_CERTS",
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
)
#: Egyetlen ERE, a unit ExecStart-jába: nincs benne `%`, `$`, idézőjel vagy visszaperjel (systemd és shell is olvassa).
ENV_KEEP = "|".join(_NAMES)
