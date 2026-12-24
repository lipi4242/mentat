// OpenCode server plugin: every tool call passes the Mentat gates first (see ../README.md).
import { randomBytes } from "node:crypto";
import { place, refreshIdentity, verdict } from "../gate.mjs";
import { search } from "../search.mjs";

const NOTHING = new Set(["question", "skill", "subagent"]); // a subagent's own calls come here too

function patched(text) {
  const files = [...String(text).matchAll(/^\s*\*\*\* [A-Za-z ]+: *(.+?)\s*$/gm)].map((m) => m[1]);
  if (!files.length) throw new Error("the patch names no file");
  return files;
}

function heredoc(code) {
  const end = `END_${randomBytes(12).toString("hex")}`; // random: no line of the script can close it early
  return `node <<'${end}'\n${code}\n${end}`;
}

function translate({ tool, info, input }, root) {
  const cwd = tool === "shell" && input.workdir ? place(input.workdir, root) : root;
  const as = (tool_name, tool_input) => [{ tool_name, tool_input, cwd }];
  if (NOTHING.has(tool)) return [];
  if (tool === "shell") return as("Bash", { command: input.command });
  if (tool === "read") return as("Read", { file_path: place(input.path, cwd) });
  if (tool === "write") return as("Write", { file_path: place(input.path, cwd), content: input.content });
  if (tool === "edit") return as("Edit", { file_path: place(input.path, cwd), old_string: input.oldString, new_string: input.newString });
  if (tool === "patch") return patched(input.patchText).flatMap((f) => as("Edit", { file_path: place(f, cwd) }));
  if (tool === "grep") return search({ ...input, glob: input.include }, cwd);
  if (tool === "glob") return as("Glob", { pattern: input.pattern, path: place(input.path || ".", cwd) });
  if (tool === "webfetch") return as("WebFetch", input);
  if (tool === "websearch") return as("WebSearch", input);
  // a Code Mode script has no files or shell of its own, but it has a working fetch(); its tool calls come here one by one
  if (tool === "execute") return as("Bash", { command: heredoc(input.code) });
  return as(`mcp__${info?.options?.namespace ?? tool.split("_")[0]}__${info?.name ?? tool}`, input); // unknown: may send data out
}

export default {
  id: "mentat-gates",
  async setup(ctx) {
    const root = ctx.location.directory;
    const ready = refreshIdentity(root);
    await ctx.tool.hook("execute.before", async (event) => {
      const reason = await verdict(async () => { await ready; return translate(event, root); }, root);
      if (reason) throw new Error(reason);
    });
  },
};
