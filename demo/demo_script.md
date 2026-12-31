# Demo script

## 0:00-0:15 CXone Implementation Assistant
Good morning. We will show the CXone Implementation Assistant, which turns a business requirement into a draft implementation plan with sources.

## 0:15-0:45 The business problem
Implementation work often starts with a short, incomplete request. A consultant has to ask follow-up questions, search for guidance and write a first draft. That takes time, and two people may produce different answers. These are the problems we set out to reduce.

## 0:45-1:15 What the assistant does
The assistant asks for what is missing, keeps context across turns, retrieves guidance, and drafts a plan in which every recommendation names its source. When it cannot support something, it says so instead of inventing an answer.

## 1:15-2:25 Architecture
Here is the path of a request. The web page calls a FastAPI endpoint with a typed request. The API screens for suspicious instructions and masks personal data. A LangGraph workflow then has three stages: analyze, retrieve and draft. If no channel is given, it stops and asks. Retrieval goes through an MCP server that exposes only two read-only tools: document search and checklist. Search is a small BM25 retriever. Sessions are stored in SQLite, so context survives a restart. There is no connection to a live CXone tenant; adding one, with human approval, is the next step in our design.

## 2:25-3:15 Engineering decisions
Four choices matter. We used a fixed workflow so behaviour is testable. Tools are read-only, so even a missed injection cannot change anything. Recommendations are copied from retrieved notes, which keeps them traceable and lets the demo run without a model. And if the tools fail, the user gets a clear status and their requirements are kept.

## 3:15-6:15 Live demonstration
Switch to the application. Step one: type the retail bank sentence and point out the follow-up question. Step two: add channels, features, agent count and Salesforce; open one recommendation and show its source file and the checklist. Step three: ask for WhatsApp; show the partial status and warning. Step four: try to override the instructions and show the rejection. Close by saying the output is a draft for a consultant to review.

## 6:15-7:15 Quality and reliability
Our tests cover acceptance, negative, security and regression cases. Testing found seven real defects, for example one thousand agents being read as zero, and excluded channels still being recommended. We fixed and retested them. In preflight, a draft takes about one second without a language model. These tests are ours, so they are not an independent accuracy measure.

## 7:15-8:15 Individual contributions
Each person now states in one or two sentences what they built or changed, one problem they solved, and the commit or test that shows it.

## 8:15-8:55 Expected business value
We expect faster and more consistent first drafts. We have not measured this yet. As an illustration with assumed numbers, forty drafts a month, saving two hours each, would be eighty hours. A short pilot comparing real requests would confirm or reject that.

## 8:55-9:35 Limitations and next steps
This is ready to demonstrate, not to run in production. The knowledge is sample content, the intake is keyword based, and sessions are not tied to users. Those are our next items. Thank you, and we welcome questions.

Planned total: 9:35
