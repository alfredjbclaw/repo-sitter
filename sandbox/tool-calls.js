// Print exec tool calls from the in-box OpenClaw agent DB (read-only). Usage: node tool-calls.js [sinceEpochMs]
const { DatabaseSync } = require("node:sqlite");
const db = new DatabaseSync(process.env.HOME + "/.openclaw/agents/main/agent/openclaw-agent.sqlite", { readOnly: true });
const since = Number(process.argv[2] || 0);
const cols = db.prepare("pragma table_info(transcript_events)").all().map(c => c.name);
const rows = db.prepare("select * from transcript_events order by rowid").all();
const seen = new Set();
for (const r of rows) {
  const blob = cols.map(c => r[c]).find(v => typeof v === "string" && v.includes('"type"') && v.length > 20);
  if (!blob) continue;
  let ev; try { ev = JSON.parse(blob); } catch { continue; }
  const ts = Date.parse(ev.timestamp || ev.message?.timestamp || 0) || ev.message?.timestamp || 0;
  if (since && ts && ts < since) continue;
  const content = ev.message?.content || ev.content || [];
  for (const c of Array.isArray(content) ? content : []) {
    if (c.type === "toolCall" || c.type === "tool_use") {
      const a = c.arguments || c.input || {};
      const cmd = a.command || a.cmd || JSON.stringify(a);
      if (!seen.has(c.id)) { seen.add(c.id); console.log(String(cmd).replace(/\s+/g, " ").slice(0, 170)); }
    }
  }
}
