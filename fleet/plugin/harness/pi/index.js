// Pi extension: every tool call passes the Mentat gates first (see ../README.md).
import { place, refreshIdentity, verdict } from "../gate.mjs";
import { search } from "../search.mjs";

const NOTHING = new Set(["ls", "tool_search", "codemode"]); // codemode: its scripts reach out only through tools, each of which comes here

function translate(tool, input, cwd) {
  const as = (tool_name, tool_input) => [{ tool_name, tool_input, cwd }];
  const file_path = () => place(input.path, cwd);
  if (NOTHING.has(tool)) return [];
  if (tool === "bash" || tool === "powershell") return as("Bash", { command: input.command });
  if (tool === "read") return as("Read", { file_path: file_path() });
  if (tool === "write") return as("Write", { file_path: file_path(), content: input.content });
  if (tool === "edit") return as("Edit", { file_path: file_path(), edits: input.edits });
  if (tool === "grep") return search(input, cwd);
  if (tool === "find") return as("Glob", { pattern: input.pattern, path: place(input.path || ".", cwd) });
  return as(tool.startsWith("mcp__") ? tool : `mcp__pi__${tool}`, input); // unknown: may send data out
}

export default function (pi) {
  let ready;
  pi.on("session_start", (_event, ctx) => { ready = refreshIdentity(ctx.cwd); });
  pi.on("tool_call", async (event, ctx) => {
    const reason = await verdict(async () => { await ready; return translate(event.toolName, event.input, ctx.cwd); }, ctx.cwd);
    if (reason) return { block: true, reason };
  });
  globalThis[Symbol.for("mentat.gates")] = true; // for the reporting extension: the gate is in place
}
