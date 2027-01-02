// lib/todo-host.mjs — a todo-cim, amire a token mehet: https barhova, sima http csak erre a gepre vagy maganhalora.
// Ugyanaz a szabaly, mint az engine anytime_engine/web.py-ban: LAN- vagy tailnet-cim, pont nelkuli nev,
// .local, .internal, .ts.net, .localhost, .test.
import { BlockList, isIP } from "node:net";

const NAMES = [".local", ".internal", ".ts.net", ".localhost", ".test"];
const PRIVATE = new BlockList();
// LAN (RFC 1918), sajat gep, link-local, tailnet (RFC 6598)
for (const [a, b, bits] of [[10, 0, 8], [172, 16, 12], [192, 168, 16], [127, 0, 8], [169, 254, 16], [100, 64, 10]]) {
  PRIVATE.addSubnet([a, b, 0, 0].join("."), bits, "ipv4");
}
for (const [ip, bits] of [["::1", 128], ["fc00::", 7], ["fe80::", 10]]) PRIVATE.addSubnet(ip, bits, "ipv6");

// ok-szoveg, ha a token nem mehet erre a cimre; kulonben null
export function badTodoUrl(api) {
  let u;
  try { u = new URL(api); } catch { return "TODO_API nem http(s) URL"; }
  if (u.protocol === "https:") return null;
  if (u.protocol !== "http:") return "TODO_API nem http(s) URL";
  const host = u.hostname.replace(/^\[|\]$/g, "").replace(/\.$/, "").toLowerCase(); // az URL a 127.1-et is kiirja
  const kind = isIP(host);
  const own = kind ? PRIVATE.check(host, `ipv${kind}`) : !host.includes(".") || NAMES.some((n) => host.endsWith(n));
  return own ? null : "TODO_API sima http egy nyilvános címre: a token titkosítatlanul menne, https kell";
}
