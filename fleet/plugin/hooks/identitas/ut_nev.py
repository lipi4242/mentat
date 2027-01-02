"""One path, one spelling: the macOS disk opens `~/.MENTAT` as ~/.mentat, so the gates (titok_minta,
vedett_ut) compare paths as the disk spells them. On other systems both functions change nothing.

    true_case(p)   a real path with the letter case the disk has (a part that does not exist stays as it is)
    fold(p)        a key for comparing two paths
"""
import os
import sys
import unicodedata


def true_case(p):
    if sys.platform != "darwin":
        return p
    import fcntl
    head, tail = p, []
    while head != os.path.dirname(head):
        try:
            fd = os.open(head, 0x8000 | os.O_NONBLOCK)  # O_EVTONLY: only names it, needs no read right
            try:
                got = os.fsdecode(fcntl.fcntl(fd, 50, bytes(1024)).split(b"\0")[0])  # F_GETPATH
            finally:
                os.close(fd)
            if fold(got) == fold(head):  # not another hard link's name
                return os.path.join(got, *tail)
        except OSError:
            pass
        head, tail = os.path.dirname(head), [os.path.basename(head)] + tail
    return p


def fold(p):
    return unicodedata.normalize("NFC", p).casefold() if sys.platform == "darwin" else p
