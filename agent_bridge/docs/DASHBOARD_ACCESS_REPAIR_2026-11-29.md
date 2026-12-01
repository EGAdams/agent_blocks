# Dashboard access repair — 2026-11-29

Deployed to the existing SQMC dashboard service. The enrollment security gate
had denied the owner's existing browser: Tailscale Serve proxies from loopback,
so a generic refusal of all forwarded requests also refused authenticated owner
requests. APIs returned 401 and fresh navigation had no sign-in redirect.

The existing authorization Strategy now recognizes the configured local Serve
route only when BOTH the authenticated Tailscale owner identity and the originating
machine are authorized. Host, forwarded host, HTTPS and the loopback peer must
match; generic forwarding chains and Cloudflare ingress cannot assert this trust.
No machine permissions, OAuth grants, Notes storage or firewall rules changed.
Public browser navigation to the dashboard now redirects to owner sign-in;
unauthenticated API calls still return 401. Local access still works.

Tailscale strips incoming identity headers and supplies its authenticated identity
only for tailnet traffic, not public Funnel traffic:
https://tailscale.com/docs/features/tailscale-serve#identity-headers
Cloudflare adds its ingress markers to requests reaching the origin:
https://developers.cloudflare.com/fundamentals/reference/http-headers/

Checks:
- 358 dashboard access/routing/Notes tests passed, including three new regression
  tests. The first two failed before the repair (owner Serve identity rejected;
  HTML navigation gave raw 401), then passed.
- Authorized BATI HTTPS dashboard and Notes API both 200.
- Real Chrome against the production HTTPS route: dashboard200, startup completed,
  navigation visible, Notes200, no uncaught JavaScript errors or auth failures.
  Local Chrome also passed the same checks. The WSL/SOCKS browser environment
  initially lost module loads with ERR_NETWORK_CHANGED; a fresh retry completed.
  A separate BATI Selenium check also opened the UI/Notes, but emitted one blob
  audio resource error, so it was not counted as a clean console check.
- Dad isolation ADW 32f49cff: all 22 private endpoints refused/unavailable; both
  Dad Notes endpoints 200.
- From Dad AND the public gateway host, forged real owner login/IP headers still
  returned 401 for dashboard and Notes. No private bodies were read or logged.
- Existing owner key hash and trusted-machine list unchanged, config0600.

Backup before repair:
`/home/adamsl/backups/dashboard-access-repair-20261130T013501Z/`.
It contains the prior access Strategy, HTTP gate, tests and private configuration.
To roll back only this repair, restore those source/config files and restart
`dashboard-server.service`. Do not restore the older pre-enrollment dashboard
handler or remove the machine isolation rules.

No commit/push. Unrelated dashboard and agent_blocks work preserved.
Evidence: `evidence/dashboard_access_repair_20261129/`.
