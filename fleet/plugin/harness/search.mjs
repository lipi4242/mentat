// A folder search in Claude Code's terms. The secret gate lets its `Grep` search a folder because
// that tool skips hidden and ignored files. Pi's and OpenCode's search reads hidden files, and a file
// filter such as `.env*` makes it read ignored ones too. So the gate also gets the search as the
// `rg --hidden` it really is, with the files it would open (names only, from git), or, outside a git
// repo, with the folder itself.
import { execFile } from "node:child_process";
import { statSync } from "node:fs";
import { place } from "./gate.mjs";

const quote = (s) => `'${s.replaceAll("'", "'\\''")}'`;

function git(dir, ...args) { // stdout, or null when git fails or answers "no"
  return new Promise((done) => {
    execFile("git", ["-c", "core.fsmonitor=false", ...args], { cwd: dir, maxBuffer: 1 << 28, timeout: 5000 },
      (error, out) => done(error ? null : out));
  });
}
const list = async (dir, ...args) =>
  (await git(dir, "ls-files", "-z", "--exclude-standard", ...args))?.split("\0").filter(Boolean);

/** The file filter as a regex that may match too much, never too little; null = do not filter. */
export function filter(glob) {
  if (!glob || glob.startsWith("!")) return null;
  let depth = 0;
  const body = glob.replace(/^\.?\//, "").replace(/\[!/g, "[^").replace(/\*\*\/|\*+|\?|[{},]|[.+^$()|\\](?![^[]*\])/g, (t) => {
    if (t === "**/") return "(?:.*/)?";
    if (t[0] === "*") return ".*";
    if (t === "?") return ".";
    if (t === "{") return depth++, "(?:";
    if (t === "}") return depth-- > 0 ? ")" : "\\}";
    if (t === ",") return depth > 0 ? "|" : ",";
    return `\\${t}`;
  });
  try { return new RegExp(`(?:^|/)${body}/?$`, "i"); } catch { return null; }
}

async function opened(dir, glob) {
  const seen = await list(dir, "--cached", "--others");
  const ignored = glob ? await list(dir, "--others", "--ignored", "--directory") : [];
  // no repo, or a search started inside an ignored folder (git lists nothing there, the search does)
  if (!seen || !ignored || (await git(dir, "check-ignore", dir)) !== null) return ["."];
  const only = filter(glob);
  return [...seen, ...ignored].filter((f) => !only || only.test(f));
}

export async function search({ pattern, path, glob }, cwd) {
  const at = place(path || ".", cwd);
  const calls = [{ tool_name: "Grep", tool_input: { pattern, path: at, ...(glob ? { glob } : {}) }, cwd }];
  if (!statSync(at, { throwIfNoEntry: false })?.isDirectory()) return calls;
  const files = await opened(at, glob);
  if (files.length) calls.push({ tool_name: "Bash", tool_input: { command: `rg --hidden -e x -- ${files.map((f) => quote(`./${f}`)).join(" ")}` }, cwd: at });
  return calls;
}
