"""A single-page UI for the RAG API: ask a question, see the answer with clickable citations, the evidence behind each one,
and a clear 'no answer' state. Plain HTML + JS (no build step, no external requests). Everything that comes from the API
(answers, documents) is inserted with textContent, never innerHTML, because it is untrusted text."""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ask the documents</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1b1f24;--mute:#5b6570;--line:#dfe3e8;--accent:#2457d6;--ok:#176b3a;--okbg:#e4f4ea;--warn:#8a5a00;--warnbg:#fff3d6;--no:#8a2b2b;--nobg:#fbe7e7;--code:#f0f2f5}
@media (prefers-color-scheme:dark){:root{--bg:#14171b;--card:#1d2127;--ink:#e8ebef;--mute:#9aa4af;--line:#323943;--accent:#7aa2ff;--ok:#7fd69e;--okbg:#17301f;--warn:#f0c46a;--warnbg:#33290f;--no:#ff9b9b;--nobg:#3a1d1d;--code:#262b33}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:820px;margin:0 auto;padding:24px 16px 64px}h1{font-size:1.4rem;margin:0 0 4px}p.sub{margin:0 0 18px;color:var(--mute)}
form{display:flex;gap:8px;flex-wrap:wrap}input[type=text]{flex:1 1 320px;padding:11px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
select,button{padding:11px 14px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink);font:inherit}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff;cursor:pointer}button:disabled{opacity:.6}
.chips{margin:10px 0 0;display:flex;gap:6px;flex-wrap:wrap}.chips button{font-size:.85rem;padding:5px 10px;cursor:pointer;color:var(--mute)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-top:18px}
.badge{display:inline-block;font-size:.78rem;font-weight:600;padding:2px 9px;border-radius:99px;margin-right:6px}
.ok{background:var(--okbg);color:var(--ok)}.warn{background:var(--warnbg);color:var(--warn)}.no{background:var(--nobg);color:var(--no)}.plain{background:var(--code);color:var(--mute)}
.answer{font-size:1.08rem;margin:12px 0 4px;white-space:pre-wrap}.cite{border:0;background:var(--code);color:var(--accent);border-radius:5px;padding:0 6px;margin:0 1px;font:inherit;font-size:.8em;cursor:pointer;vertical-align:super}
h2{font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:18px 0 8px}
.src{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-bottom:8px}.src.hl{outline:2px solid var(--accent)}
.src .where{font-weight:600}.src .meta{color:var(--mute);font-size:.85rem}.src blockquote{margin:8px 0 4px;padding-left:10px;border-left:3px solid var(--accent);color:var(--ink)}
.src button.more{margin-top:6px;font-size:.82rem;padding:3px 9px;cursor:pointer}pre{white-space:pre-wrap;background:var(--code);padding:10px;border-radius:8px;margin:8px 0 0;font:inherit;font-size:.9rem}
ul{margin:6px 0 0;padding-left:20px}.small{color:var(--mute);font-size:.85rem;margin-top:12px}
</style></head><body><main>
<h1>Ask the documents</h1><p class="sub">Answers come only from the knowledge base and always show their sources. If the documents do not say, you get a clear "no answer".</p>
<form id="f"><input id="q" type="text" placeholder="Ask a question..." autocomplete="off" required minlength="3" maxlength="1000" aria-label="Question">
<select id="dt" aria-label="Filter by document type"><option value="">All document types</option></select><button class="primary" id="go">Ask</button></form>
<div class="chips" id="chips"></div><div id="out" aria-live="polite"></div>
<script>
const $=id=>document.getElementById(id);
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
const SAMPLES=["How many days of annual leave do full-time employees get?","How long is customer data kept after a contract ends?","How much time off do new parents get?","What is the capital of France?"];
SAMPLES.forEach(s=>{const b=el("button",null,s);b.type="button";b.onclick=()=>{$("q").value=s;$("f").requestSubmit()};$("chips").appendChild(b)});
fetch("/filters").then(r=>r.json()).then(v=>(v.doc_type||[]).forEach(t=>{const o=el("option",null,t);o.value=t;$("dt").appendChild(o)})).catch(()=>{});
const where=c=>[c.file,c.page?"page "+c.page:null,c.section?'section "'+c.section+'"':null].filter(Boolean).join(", ");
function sourceCard(c){const d=el("div","src");d.id="src"+c.ref;d.appendChild(el("div","where","["+c.ref+"] "+where(c)));
 const m=[c.doc_type,c.department,c.updated?"updated "+c.updated:null].filter(Boolean).join(" · ");if(m)d.appendChild(el("div","meta",m));
 if(c.evidence)d.appendChild(el("blockquote",null,c.evidence));
 const b=el("button","more","Show full passage");b.type="button";let pre=null;
 b.onclick=async()=>{if(pre){pre.remove();pre=null;b.textContent="Show full passage";return}
  const r=await fetch(c.url);const j=await r.json();pre=el("pre",null,j.text);d.appendChild(pre);b.textContent="Hide passage"};
 d.appendChild(b);return d}
function render(r){const out=$("out");out.replaceChildren();const card=el("div","card");
 if(r.status==="no_answer"){const h=el("div");h.appendChild(el("span","badge no","No answer"));h.appendChild(el("span","badge plain",r.reason));card.appendChild(h);
  card.appendChild(el("div","answer",r.no_answer.message));
  if(r.no_answer.closest_topics.length){card.appendChild(el("h2",null,"Closest topics (not answers)"));const ul=el("ul");
   r.no_answer.closest_topics.forEach(t=>ul.appendChild(el("li",null,where(t))));card.appendChild(ul)}}
 else{const h=el("div");h.appendChild(el("span","badge ok","Answered"));
  h.appendChild(el("span","badge "+(r.confidence==="high"?"ok":r.confidence==="medium"?"warn":"no"),"confidence: "+r.confidence));
  r.fallbacks_used.forEach(f=>h.appendChild(el("span","badge plain",f)));card.appendChild(h);
  const a=el("div","answer");r.answer.split(/(\[\d+\])/).forEach(p=>{const m=p.match(/^\[(\d+)\]$/);
   if(m){const b=el("button","cite",m[1]);b.type="button";b.title="Show source "+m[1];b.onclick=()=>{const s=$("src"+m[1]);if(s){s.scrollIntoView({block:"center",behavior:"smooth"});s.classList.add("hl");setTimeout(()=>s.classList.remove("hl"),1600)}};a.appendChild(b)}
   else a.appendChild(document.createTextNode(p))});card.appendChild(a);
  if(!r.grounding.passed)card.appendChild(el("div","badge warn","Some statements could not be verified against the sources"));
  card.appendChild(el("h2",null,"Sources"));r.sources.forEach(c=>card.appendChild(sourceCard(c)))}
 (r.warnings||[]).forEach(w=>card.appendChild(el("div","small","Note: "+w)));
 card.appendChild(el("div","small",r.provider.name+" · "+r.timings_ms.total+" ms"));out.appendChild(card)}
$("f").onsubmit=async e=>{e.preventDefault();const go=$("go");go.disabled=true;go.textContent="Asking...";
 try{const body={question:$("q").value};if($("dt").value)body.filters={doc_type:$("dt").value};
  const r=await fetch("/ask",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)});
  if(!r.ok){const t=await r.text();throw new Error(r.status+" "+t.slice(0,200))}render(await r.json())}
 catch(err){$("out").replaceChildren(el("div","card",String(err.message||err)))}finally{go.disabled=false;go.textContent="Ask"}};
</script></main></body></html>"""
