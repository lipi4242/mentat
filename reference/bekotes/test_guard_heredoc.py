"""What a command really touches: heredocs, comments, plain variables, a GET with query data.

Measured on an always-on agent's own two sessions (586 calls): a letter, a commit message or a note
was read as shell commands, and `S=/x; … $S/y` as a file named `$S/y`; each stopped honest work.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import unittest

from szerep_bash import analyse, commands
from szerep_kapu import _bash
from test_guard_kint import KintBase


def names(cmd):
    return [n for n, *_ in commands(cmd, "/w") if n]


class Heredoc(unittest.TestCase):
    def test_a_text_body_is_neither_command_nor_path(self):
        for cmd in ("bin/send.sh <<'EOF'\nit's \"/Users/a/b\" > c; rm -rf /x\nEOF",
                    "git commit -q -F - <<'EOF'\nfix: don't touch /Users/a/b\nEOF",
                    "git commit -m \"$(cat <<'EOF'\nfix: don't touch /Users/a/b\nEOF\n)\"",
                    "cat >> notes.md <<-EOF\n\t- /Users/a/b isn't ours\n\tEOF"):
            reads, writes = analyse(cmd, "/w")
            self.assertFalse([p for p in reads + writes if "Users" in p], cmd)
            self.assertNotIn("rm", names(cmd), cmd)

    def test_the_command_after_the_body_still_counts(self):
        cmd = "cat > a.md <<'EOF'\nit's text\nEOF\ncat /Users/a/b; rm -rf /Users/x"
        self.assertIn("/Users/a/b", analyse(cmd, "/w")[0])
        self.assertIn("/Users/x", analyse(cmd, "/w")[1])

    def test_a_body_that_a_shell_runs_is_commands(self):
        for cmd in ("bash <<'X'\nrm -rf /Users/x\nX", "cat <<'X' | bash\nrm -rf /Users/x\nX",
                    "ssh box 'bash -s' <<'X'\nrm -rf /Users/x\nX", "cat > y <<X\n$(rm -rf /Users/x)\nX",
                    "echo \"a << X\"\nrm -rf /Users/x\nX", "cat <<X\nrm -rf /Users/x\n",
                    "echo $((1<<2))\nrm -rf /Users/x\n2", "cat <<< x\nrm -rf /Users/x"):
            self.assertIn("/Users/x", analyse(cmd, "/w")[1], cmd)

    def test_a_script_body_is_read_for_paths_but_its_signs_are_not_redirects(self):
        for cmd in ("python3 - <<'E'\n# don't\nif 3 > 2: print(open('/Users/a/b').read(), '</p>', 4 / 2)\nE",
                    "cat > t.py <<'E'\nif 3 > 2: open('/Users/a/b')\nE"):
            reads, writes = analyse(cmd, "/w")
            self.assertIn("/Users/a/b", reads, cmd)
            self.assertNotIn("/", reads, cmd)
            self.assertNotIn("/w/2", writes, cmd)

    def test_a_comment_hides_nothing_and_breaks_nothing(self):
        for cmd in ("ls # it's fine\ncat /Users/a/b", "echo a # note\ncat /Users/a/b"):
            self.assertIn("/Users/a/b", analyse(cmd, "/w")[0], cmd)
        self.assertIn("/Users/a/b", analyse("echo it's; cd /Users/a/b; ls", "/w")[0])  # an unclosed quote


class Variables(unittest.TestCase):
    def test_a_plain_variable_is_followed(self):
        self.assertIn("/Users/a/b", analyse("D=/Users/a; cat $D/b", "/w")[0])
        self.assertIn("/Users/a/b", analyse("export D=/Users/a && cat \"${D}/b\"", "/w")[0])
        self.assertEqual(analyse("S=/tmp/q; cat > $S/a.py <<'E'\nx=1\nE", "/w")[1], ["/tmp/q/a.py"])

    def test_a_computed_or_loop_variable_is_not_guessed(self):
        for cmd in ("D=/Users/a; D=$(pwd); cat $D/b", "D=/Users/a; for D in x y; do cat $D/b; done",
                    "D=/Users/a; read D; cat $D/b"):
            self.assertNotIn("/Users/a/b", analyse(cmd, "/w")[0], cmd)


class Post(unittest.TestCase):
    def test_query_data_of_a_get_is_not_sending(self):
        get = "curl -s %s https://api.example.com/x --data-urlencode q=a"
        self.assertNotIn("post", _bash("/w", get % "-G", "/w"))
        self.assertNotIn("post", _bash("/w", get % "--get", "/w"))
        self.assertIn("post", _bash("/w", get % "", "/w"))
        self.assertIn("post", _bash("/w", get % "-G -X POST", "/w"))
        self.assertIn("post", _bash("/w", get.replace("q=a", "q@list") % "-G", "/w"))  # a file goes out
        self.assertNotIn("post", _bash("/w", "curl -X GET https://api.example.com/x", "/w"))
        for method in ("-X DELETE", "-XPOST", "--request=PUT", "-X $M"):
            self.assertIn("post", _bash("/w", "curl %s https://api.example.com/x" % method, "/w"), method)


class Guard(KintBase):
    def test_outside_files_are_still_asked_about(self):
        self.assertEqual(self.bash("D=~/business; cat $D/x.txt"), "ask")
        self.assertEqual(self.bash("ls # it's\ncat ~/business/x.txt"), "ask")
        self.assertEqual(self.bash("python3 - <<'E'\nprint(open('%s/business/x.txt').read())\nE" % self.home), "ask")
        self.assertEqual(self.bash("cat > agy/b.md <<'E'\nit's about ~/business/x.txt\nE"), "allow")


if __name__ == "__main__":
    unittest.main()
