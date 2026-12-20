# MCP architecture note

> Written against MCP spec revision **2026-07-28** (the current revision when this was written) and the **Python SDK v2**.
> Most older tutorials teach the previous, handshake-based revisions (2025-11-25 and earlier); both are covered below.

## 1. What MCP is, and why it exists

The **Model Context Protocol** is an open standard for connecting AI applications to external tools and data.
Without a standard, every AI app needs a custom integration for every tool: **N apps x M tools = N x M integrations**.
With MCP each app implements the client side once and each tool implements the server side once: **N + M**.

## 2. The three roles

| Role | What it is | Responsibilities |
|---|---|---|
| **Host** | The AI application the user talks to (a chat app, an IDE, your agent) | Owns the model and the conversation. Creates one client per server. **Decides what the model may do** (allow-lists, human approval). |
| **Client** | A component *inside* the host; one per server connection | Speaks the protocol (JSON-RPC 2.0): version negotiation, requests, results, errors. |
| **Server** | A program exposing capabilities | Offers **tools, resources, prompts**. Never calls the model itself; it only answers requests. |

### Diagram 1 - Host / Client / Server

```mermaid
flowchart LR
    U([User]) <--> H

    subgraph H["HOST - the AI application"]
        direction TB
        M["LLM + agent loop"]
        P["Policy: allow-list, human approval, logging"]
        C1["MCP client A"]
        C2["MCP client B"]
        M --- P
        P --- C1
        P --- C2
    end

    C1 <-->|"stdio (local subprocess)"| S1
    C2 <-->|"Streamable HTTP (remote)"| S2

    subgraph S1["MCP server A (local)"]
        T1["Tools"]
        R1["Resources"]
        PR1["Prompts"]
    end
    subgraph S2["MCP server B (remote)"]
        T2["Tools"]
        R2["Resources"]
    end
    S1 --> F[("Files / DB / APIs")]
    S2 --> W[("SaaS / web services")]
```

Rules of thumb: **one client <-> one server**; the host aggregates many clients; the model only ever sees what the host chooses to show it.

## 3. The three server primitives

| Primitive | What it is | Who decides to use it | Example in this repo |
|---|---|---|---|
| **Tools** | Functions that *do* something (compute, search, write) with a JSON-Schema for their arguments | The **model** | `calculator`, `search_docs`, `add_note`, `delete_note` |
| **Resources** | Read-only context identified by a **URI** (files, records, app data); can be templated | The **application** | `docs://handbook.md`, `notes://all`, template `docs://{filename}` |
| **Prompts** | Reusable, parameterised message templates | The **user** | `summarize_doc`, `explain_concept`, `triage_notes` |

Tool definitions also carry **annotations** (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`).
These are *hints supplied by the server*: useful for UX and policy, but never a security guarantee.

## 4. The wire: JSON-RPC 2.0 over a transport

* **stdio** (local): the client launches the server as a subprocess. Messages are **one JSON-RPC message per line** on stdin/stdout.
  `stdout` is reserved for protocol messages; logs go to `stderr`. Closing stdin is the shutdown signal.
* **Streamable HTTP** (remote): the same messages over HTTP POST (with optional streaming).

### Diagram 2 - a modern (2026-07-28) session: stateless

```mermaid
sequenceDiagram
    autonumber
    participant H as Host (+ MCP client)
    participant S as MCP server (subprocess)

    H->>S: spawn process (stdio)
    H->>S: server/discover  {_meta: protocolVersion, clientInfo}
    S-->>H: supportedVersions, capabilities, serverInfo, instructions
    Note over H,S: No handshake. Each request below is self-describing.
    H->>S: tools/list  {_meta: protocolVersion, ...}
    S-->>H: {resultType: complete, tools: [...]}
    H->>S: tools/call calculator {expression: "12*(3+4)"}  {_meta: ...}
    S-->>H: {resultType: complete, content: [...], structuredContent: {...}, isError: false}
    H->>S: resources/read {uri: "docs://handbook.md"}
    S-->>H: {contents: [{uri, mimeType, text}]}
    H--xS: close stdin  (graceful shutdown)
```

### Diagram 3 - a legacy (2025-11-25) session, and how the client falls back

```mermaid
sequenceDiagram
    autonumber
    participant H as Host (+ MCP client)
    participant S as Older MCP server

    H->>S: server/discover  (probe)
    S-->>H: error -32601 "Method not found"  (or silence -> timeout)
    Note over H: Any other error or no answer => legacy server. Fall back.
    H->>S: initialize {protocolVersion: 2025-11-25, capabilities, clientInfo}
    S-->>H: {protocolVersion, capabilities, serverInfo}
    H->>S: notifications/initialized
    Note over H,S: Session is now established (stateful).
    H->>S: tools/list
    S-->>H: {tools: [...]}
    H->>S: ping
    S-->>H: {}
```

Important rule from the spec: if the probe returns a *modern* error such as "unsupported protocol version" (it lists the versions it supports),
the client must **not** fall back to `initialize`; it should retry with a supported version or report the problem.

### What changed in 2026-07-28 (the part most tutorials miss)

| Topic | 2025-11-25 and earlier | 2026-07-28 |
|---|---|---|
| Session start | `initialize` request + `notifications/initialized` | none; optional `server/discover` |
| Version / client info | exchanged once in the handshake | **in every request's `_meta`** |
| Results | plain | carry `resultType: "complete"`; list results are cacheable (`ttlMs`, `cacheScope`) |
| Server asking the client something (e.g. user input) | server -> client requests | a **tool call answers with an "input required" result** and is retried (multi-round-trip) |
| `ping` | exists | removed |
| Scaling | sticky sessions | any request can reach any server instance |

Sources: the spec's versioning, `server/discover` and stdio pages, plus the Python SDK v2 docs. Details such as the removal of `ping` and the cache fields on list results come from SDK/implementation notes tracking the revision, so check the spec schema before relying on them in production.

## 5. Two error channels

| Channel | When | Shape | Who reads it |
|---|---|---|---|
| **Tool execution error** | the tool ran (or its arguments were invalid) and failed | normal result with `isError: true` and a message | the **model** (so it can fix its call) |
| **Protocol error** | unknown tool / resource / prompt / method / version | JSON-RPC `error` object (`code`, `message`, `data`) | the **client / host** |

(The numeric codes in this repo's teaching server follow JSON-RPC conventions: -32601 method not found, -32602 invalid params,
-32002 resource not found. For production, use the exact codes defined in the spec schema.)

## 6. Trust and security model

* The **host is the trust boundary**. A server is a provider of capabilities, not an authority.
* Tool **names, descriptions and results are untrusted input** to the model (prompt-injection / tool-poisoning risk).
* **Human approval** for anything that writes, deletes, sends or spends. This repo's host runs a tool automatically only if it **explicitly** declares `readOnlyHint: true`; unannotated tools are treated as unsafe.
* **Least privilege:** give a server only the files, network and tokens its task needs. This repo's sandbox server can read one folder and write one file, has no shell or network, and refuses `..`, absolute paths, sub-folders and symlink escapes.
* **Do not inherit secrets:** the child process receives a minimal environment, not yours.
* **Namespacing:** the host exposes `server__tool` so two servers can never shadow each other's tools.
* Prefer **official reference servers / vetted registry entries**, pin versions, read the code, run them in a sandbox.

## 7. How this maps to the code

| Concept | File |
|---|---|
| Server capabilities (tools / resources / prompts + safety) | `mcp_lab/capabilities.py` |
| Server protocol, both eras (from scratch) | `mcp_lab/server_raw.py` |
| Same server with the official SDK v2 | `mcp_lab/server_sdk.py` |
| Client: stdio, probe + fallback, wire log (from scratch) | `mcp_lab/client_raw.py` |
| Same client with the official SDK v2 | `mcp_lab/client_sdk.py` |
| Host: many servers, catalog, policy, approval | `mcp_lab/host.py` (+ `planner.py` as an offline stand-in for the LLM) |
| End-to-end run | `python -m mcp_lab.demo` -> `sample_outputs/` |
