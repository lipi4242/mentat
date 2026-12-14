"""The address and private-name half of the bug-report redaction (mentat_bugreport_redact.py):
IPv4 and IPv6 addresses outside the documentation ranges, and whole-word private names.
"""
import ipaddress
import re

IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
IPV6 = re.compile(r"(?<![0-9A-Fa-f:.])\[?((?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?:%[\w.]+)?)\]?(?![\w:])")
DOC_NETS = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "0.0.0.0/32", "192.0.2.0/24",
                                              "198.51.100.0/24", "203.0.113.0/24", "::1/128", "::/128",
                                              "2001:db8::/32")]


def _ip6(m):
    try:
        ip = ipaddress.ip_address(m.group(1).split("%")[0])
    except ValueError:
        return m.group(0)  # 12:34:56 is a time, not an address
    return m.group(0) if any(ip in n for n in DOC_NETS if n.version == 6) else "<ip>"


def _ip(m):
    try:
        ip = ipaddress.ip_address(m.group(0))
    except ValueError:
        return m.group(0)  # 1.2.3.999 is a version string, not an address
    return m.group(0) if any(ip in n for n in DOC_NETS) else "<ip>"


def _name_rx(name):
    parts = [re.escape(p) for p in re.split(r"[\s_.-]+", name.strip()) if p]
    return re.compile(r"(?<!\w)" + r"[\s_.-]*".join(parts) + r"(?!\w)", re.I) if parts else None


# A PART of a name that is an ordinary word is not private: "media-agent" must not make "agent" in
# the footer a stop. Whole names still match; an e-mail's domain keeps its own label ("example-family"
# of example-family.com) but not its TLD or a mail provider ("com", "gmail" would stop every report).
COMMON_PARTS = {"agent", "assistant", "mentat", "bot", "admin", "server", "box", "user", "root", "home",
                "dev", "main", "test", "the", "and", "for", "you", "mail", "fleet", "brain", "engine",
                "gmail", "googlemail", "outlook", "hotmail", "yahoo", "icloud", "proton", "protonmail", "live",
                "gmx", "freemail", "citromail", "users", "noreply"}


def _parts(name):
    local, _, domain = name.partition("@")
    labels = re.split(r"[\s_.-]+", local) + (domain.split(".")[:-1] if domain else [])
    return {p for p in labels if p.lower() not in COMMON_PARTS}


def name_patterns(names):
    """Whole-word patterns, longest first; names under 3 characters would wreck ordinary words."""
    out = []
    every = {n.strip() for n in names if n} | {part for n in names if n for part in _parts(n)}
    for n in sorted({n for n in every if len(n) >= 3}, key=len, reverse=True):
        rx = _name_rx(n)
        if rx:
            out.append(rx)
    return out
