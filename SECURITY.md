# Blood Route security policy

## Report a vulnerability privately

On [Blood Route's Security page](https://github.com/lestercrafton/blood-route/security),
choose **Report a vulnerability** if available. This opens GitHub's private report form.
If the option is missing, [request a private contact](https://github.com/lestercrafton/blood-route/issues/new)
using only the title “Private contact requested” and no details. Wait for
[`@lestercrafton`](https://github.com/lestercrafton) to confirm a private channel.
Keep technical details out of public issues, pull requests and CI logs.

In the private report, include the affected release or commit, component,
operating system, Blood and Python versions, expected behavior and observed
impact. Use a small, fictional example that reproduces the issue locally.
Omit customer text, receipts, credentials, private identifiers and real
financial data. If you encounter another person's data, stop testing and
describe the exposure without copying the data.

## Scope

Blood Route is experimental. Include the version you tested, even if the
problem affects an older release. If safe, check whether it also occurs
on the current `main` branch.

Please report unexpected behavior such as a local label despite a required
human review, cross-scope evidence reuse, unintended data in MCP errors,
or a spending-cap check that accepts an out-of-range amount.

- **Routing.** The host supplies the scope, reviewed examples, freshness
  and review requirements. Verify these inputs independently. A suggested
  queue or intent grants no permission to act.
- **Local data.** A lookup key can contain the entire request. Restrict
  access to inputs, outputs and host logs. Replaying a receipt checks
  consistency with supplied evidence. It cannot identify the author or
  establish the truth of that evidence.
- **USD example.** The [arithmetic checker](money/README.md) evaluates one
  proposed line item against a supplied cap. It has no account access or
  authority to reserve or transfer funds.
