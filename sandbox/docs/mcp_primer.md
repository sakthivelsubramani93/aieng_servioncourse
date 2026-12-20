# MCP primer (sandbox sample)

The Model Context Protocol (MCP) is an open standard for connecting AI applications to tools and data.
A host is the AI application. It creates one client per server. A server exposes tools, resources and prompts.
Tools are actions the model can invoke. Resources are read-only context identified by a URI.
Prompts are reusable templates that a user can choose. Messages are JSON-RPC 2.0.
Local servers usually run as a subprocess and talk over stdio. Remote servers use Streamable HTTP.
