# Owner service boundary

Applied policies for [Dad's enrollment](../../docs/DAD_ENROLLMENT_COMPLETE_2026-11-29.md):

- `sqmc-owner-services.nft`: private SQMC ports and actual WSL loopback traffic.
- `bati-owner-services.nft`: private BATI ports and inbound container forwarding.
- `owner-service-boundary.service`: persistent Linux policy. Stop/disable removes
  only its own nftables table; existing Tailscale chains are preserved.
- `bati-windows-owner-boundary.ps1`: backs up firewall/portproxy state and adds
  one named rule for non-owner tailnet TCP callers. Existing proxies and owner
  source addresses remain. Remove only `ADW-OwnerServices-TailnetBoundary` to
  undo it. The script refuses to overwrite an existing rule; reconcile first.

These policies authorize callers on receiving owner machines. Dad retains full
ordinary development/network capabilities on his own computer. New owner
machines need enrollment in the receiving policies. Forwarding headers do not
identify an owner. Public dashboard HTTP proxies also require authentication.

The read-only `adws/adw_dad_isolation_check.py` uses the existing SSSF harness.
Run it on Dad. It checks private-service refusals and healthy Dad Notes endpoints,
without reading private bodies. Tests reject both private HTTP 200 responses
and an outage of Dad's own service.
