const fs = require("fs"), path = require("path");
const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
const C = pres.SchemeColor;
const title = { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9, h: 0.8, fontSize: 28, bold: true, color: C.text2, margin: 0 }, text: "" } };
const body = (w) => ({ placeholder: { options: { name: "body", type: "body", x: 0.5, y: 1.35, w, h: 3.8, fontSize: 18, color: C.text1, valign: "top", margin: 0 }, text: "" } });
pres.defineSlideMaster({ title: "CONTENT", background: { color: "FFFFFF" }, objects: [title, body(9)] });
pres.defineSlideMaster({ title: "SPLIT", background: { color: "FFFFFF" }, objects: [title, body(4.6)] });
pres.defineSlideMaster({ title: "PLAIN", background: { color: "FFFFFF" }, objects: [title] });

// [title, seconds, layout, bullets, spoken script]
const S = [
 ["CXone Implementation Assistant", 15, "CONTENT", ["From business requirement to a sourced draft plan", "Capstone demo: [Team name]"],
  "Good morning. We will show the CXone Implementation Assistant, which turns a business requirement into a draft implementation plan with sources."],
 ["The business problem", 30, "CONTENT", ["Requirements arrive as free text and are often incomplete", "Consultants search scattered notes to build each first draft", "Quality depends on who writes it, and gaps surface late"],
  "Implementation work often starts with a short, incomplete request. A consultant has to ask follow-up questions, search for guidance and write a first draft. That takes time, and two people may produce different answers. These are the problems we set out to reduce."],
 ["What the assistant does", 30, "CONTENT", ["Asks for missing details and remembers the conversation", "Retrieves notes and builds a checklist through MCP tools", "Drafts recommendations with a source for each one", "Flags unsupported requests for specialist review"],
  "The assistant asks for what is missing, keeps context across turns, retrieves guidance, and drafts a plan in which every recommendation names its source. When it cannot support something, it says so instead of inventing an answer."],
 ["Architecture", 70, "PLAIN", null,
  "Here is the path of a request. The web page calls a FastAPI endpoint with a typed request. The API screens for suspicious instructions and masks personal data. A LangGraph workflow then has three stages: analyze, retrieve and draft. If no channel is given, it stops and asks. Retrieval goes through an MCP server that exposes only two read-only tools: document search and checklist. Search is a small BM25 retriever. Sessions are stored in SQLite, so context survives a restart. There is no connection to a live CXone tenant; adding one, with human approval, is the next step in our design."],
 ["Engineering decisions", 50, "CONTENT", ["A fixed workflow, not a free-running agent: predictable and testable", "Read-only tools: a manipulated prompt cannot change a tenant", "Grounded drafting without an LLM by default; Claude summary optional", "Fallback status when knowledge tools are unavailable"],
  "Four choices matter. We used a fixed workflow so behaviour is testable. Tools are read-only, so even a missed injection cannot change anything. Recommendations are copied from retrieved notes, which keeps them traceable and lets the demo run without a model. And if the tools fail, the user gets a clear status and their requirements are kept."],
 ["Live demonstration", 180, "SPLIT", ["1. Vague request: it asks a question", "2. Full requirement: sourced draft and checklist", "3. Add WhatsApp: flagged as unsupported", "4. Injection attempt: rejected"],
  "Switch to the application. Step one: type the retail bank sentence and point out the follow-up question. Step two: add channels, features, agent count and Salesforce; open one recommendation and show its source file and the checklist. Step three: ask for WhatsApp; show the partial status and warning. Step four: try to override the instructions and show the rejection. Close by saying the output is a draft for a consultant to review."],
 ["Quality and reliability", 60, "CONTENT", ["18 test methods pass, including 9 acceptance scenarios", "7 defects found by testing were fixed for the tested cases", "Preflight, 20 runs: draft step median about 0.95 s, no LLM", "Controls: input screening, data masking, read-only tools, fallbacks"],
  "Our tests cover acceptance, negative, security and regression cases. Testing found seven real defects, for example one thousand agents being read as zero, and excluded channels still being recommended. We fixed and retested them. In preflight, a draft takes about one second without a language model. These tests are ours, so they are not an independent accuracy measure."],
 ["Individual contributions", 60, "CONTENT", ["[Name 1]: API, contracts and sessions: [evidence link]", "[Name 2]: RAG and MCP tools: [evidence link]", "[Name 3]: LangGraph workflow and UI: [evidence link]", "[Name 4]: testing, security and defect fixes: [evidence link]"],
  "Each person now states in one or two sentences what they built or changed, one problem they solved, and the commit or test that shows it."],
 ["Expected business value", 40, "CONTENT", ["Faster first drafts and more consistent discovery questions", "Fewer missed items through a standard checklist", "Illustration only: 40 drafts × (3 h manual − 1 h review) = 80 h a month", "Next: time 10 real requests with and without the assistant"],
  "We expect faster and more consistent first drafts. We have not measured this yet. As an illustration with assumed numbers, forty drafts a month, saving two hours each, would be eighty hours. A short pilot comparing real requests would confirm or reject that."],
 ["Limitations and next steps", 40, "CONTENT", ["Sample notes, not official NiCE documentation", "Keyword intake; regex screening can be bypassed", "Shared API key: any holder with a session ID can read it", "Next: approved content, user sign-in, LLM extraction, approval and sandbox"],
  "This is ready to demonstrate, not to run in production. The knowledge is sample content, the intake is keyword based, and sessions are not tied to users. Those are our next items. Thank you, and we welcome questions."],
];

for (const [heading, , layout, bullets, notes] of S) {
  const s = pres.addSlide({ masterName: layout });
  s.addText(heading, { placeholder: "title" });
  if (bullets) s.addText(bullets.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < bullets.length - 1, paraSpaceAfter: 12 } })), { placeholder: "body" });
  if (heading === "Live demonstration")
    s.addImage({ path: path.join(__dirname, "fallback_screenshot.png"), x: 5.4, y: 1.35, w: 4.1, h: 3.7, sizing: { type: "contain", w: 4.1, h: 3.7 }, altText: "Application screenshot" });
  if (heading === "Architecture") {
    const box = (t, x, y) => s.addText(t, { shape: pres.ShapeType.roundRect, x, y, w: 2.1, h: 0.85, fontSize: 14, align: "center", color: C.text1, fill: { color: C.background2 }, line: { color: C.accent1 }, rectRadius: 0.08 });
    const arrow = (x, y, w, h) => s.addShape(pres.ShapeType.line, { x, y, w, h, line: { color: C.accent1, width: 1.5, endArrowType: "triangle" } });
    ["Web UI", "FastAPI: auth, screening, masking", "LangGraph: analyze, retrieve, draft"].forEach((t, i) => box(t, 0.5 + i * 3.45, 1.5));
    arrow(2.6, 1.92, 1.35, 0); arrow(6.05, 1.92, 1.35, 0);
    box("SQLite sessions", 3.95, 3.4); box("MCP server: search, checklist", 7.4, 3.4); box("BM25 index and sample notes", 7.4, 4.55);
    arrow(5.0, 2.35, 0, 1.05); arrow(8.45, 2.35, 0, 1.05); arrow(8.45, 4.25, 0, 0.3);
  }
  s.addNotes(notes);
}

const clock = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
let at = 0, md = "# Demo script\n";
for (const [heading, seconds, , , notes] of S) {
  md += `\n## ${clock(at)}-${clock(at + seconds)} ${heading}\n${notes}\n`;
  at += seconds;
}
md += `\nPlanned total: ${clock(at)}\n`;
fs.writeFileSync(path.join(__dirname, "demo_script.md"), md);
pres.writeFile({ fileName: path.join(__dirname, "CXone_Assistant_Demo.pptx") }).then(() => console.log("total", clock(at)));
