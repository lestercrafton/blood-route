# Blood Route 0.3.0 for Antigravity

Build the CLI from the [repository root](https://github.com/lestercrafton/blood-route#quickstart). The example MCP configuration assumes the client starts in that directory. Otherwise replace `mcp_stdio.py` with its absolute path in your local configuration.

The [MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.lestercrafton%2Fblood-route) identifies the server. On startup, check that the local server reports version 0.3.0 and advertises all three read-only tools.

| Tool | Use |
| --- | --- |
| `route_key` | Compute an exact or folded lookup key. The key may reveal the original input. |
| `route_decide` | Check one proposed label against a reviewed example and the supplied policy flags. |
| `route_consensus` | Compare a small batch of queries with a single collection of reviewed labels and obtain an advisory receipt. |

For `route_consensus`, pass the contents of [the fictional example](../../examples/consensus.json) directly as the tool arguments. The first query receives the label `order_status`. Five others defer. Provide only redacted or synthetic data. Use `mode` set to `consensus`, one scope, at most 128 reviewed pairs and 1 to 8 uniquely identified queries. Text, label and scope fields are each limited to 256 UTF-8 bytes, with 128 bytes for IDs. The complete request including its JSON-RPC envelope and newline must fit in 65,536 bytes. There is no path argument.

The server reads evidence supplied in the request. It cannot authenticate a review or authorize an action. Run the check in the host before model invocation to measure avoided calls. An assistant invoking these tools may already have incurred inference costs.
