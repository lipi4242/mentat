"""A windowsos folyamatlista: az átváltás mindenhol, a többi csak valódi Windowson fut."""
import os
import subprocess
import sys
import time
import unittest

from fleet import home_box, home_live, home_windows as hw

FIRST = 116444736000000000  # 1970-01-01 a Windows számlálójában
CHILD = "import subprocess, sys, time; print(subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']).pid, flush=True); time.sleep(60)"


class Clock(unittest.TestCase):
    def test_same_words_as_ps(self):
        self.assertEqual(hw.clock(FIRST), "Thu Jan  1 00:00:00 1970")
        self.assertEqual(hw.clock(FIRST + (86400 * 40 + 3661) * 10 ** 7 + 9999999), "Tue Feb 10 01:01:01 1970")


@unittest.skipUnless(os.name == "nt", "csak Windowson")
class Real(unittest.TestCase):
    def start(self, code):
        p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.kill)
        return p

    def test_a_process_is_itself_only_while_it_lives(self):
        p = self.start("import time; time.sleep(60)")
        ticks = hw._started(hw._api(), p.pid)
        self.assertTrue(hw.same(p.pid, str(ticks)))
        self.assertFalse(hw.same(p.pid, str(ticks + 1)))
        self.assertIn(p.pid, home_live.processes())
        p.kill()
        p.wait()
        self.assertFalse(hw.same(p.pid, str(ticks)))  # a fogantyúja még nyitva van, mégsem él
        self.assertNotIn(p.pid, home_live.processes())

    def test_the_machine_has_facts(self):
        facts = home_box.machine()
        self.assertGreater(facts["memory"], 1)
        self.assertTrue(facts["os"].startswith("Windows "))
        self.assertGreater(facts["disk"], 1)

    def test_stop_takes_the_children_too(self):
        p = self.start(CHILD)
        child = int(p.stdout.readline())
        self.assertIn(child, hw.processes())
        hw.stop(p.pid)
        time.sleep(1)
        self.assertFalse({child, p.pid} & set(hw.processes()))


if __name__ == "__main__":
    unittest.main()
