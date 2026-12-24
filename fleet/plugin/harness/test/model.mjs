// A stand-in model on 127.0.0.1: an OpenAI chat-completions stream that asks for the given tool
// calls one by one, then says "done". `seen` holds every message a harness sent it.
import { createServer } from "node:http";

export async function model(calls) {
  const seen = [];
  let next = 0;
  const server = createServer(async (req, res) => {
    let body = "";
    for await (const part of req) body += part;
    if (req.method !== "POST") return res.end('{"data":[]}');
    const { messages, tools } = JSON.parse(body);
    seen.push(messages);
    const call = tools?.length ? calls[next++] : undefined;
    const send = (delta, finish_reason = null) => res.write(`data: ${JSON.stringify({
      id: "x", object: "chat.completion.chunk", created: 1, model: "m", choices: [{ index: 0, delta, finish_reason }] })}\n\n`);
    res.writeHead(200, { "content-type": "text/event-stream" });
    if (call) {
      send({ role: "assistant", tool_calls: [{ index: 0, id: `call_${next}`, type: "function",
        function: { name: call.tool, arguments: JSON.stringify(call.args) } }] });
      send({}, "tool_calls");
    } else {
      send({ role: "assistant", content: "done" });
      send({}, "stop");
    }
    res.end("data: [DONE]\n\n");
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  return { seen, url: `http://127.0.0.1:${server.address().port}/v1`, close: () => { server.closeAllConnections(); server.close(); } };
}
