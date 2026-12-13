# Docker migration ADWs (offline)

This is a fixture-only migration planner for BATI Windows/WSL → Dad's Ubuntu
26.04 → rebuilt BATI. It is intentionally not a Docker, SSH, archive, or n8n
executor. `MigrationCoordinator` is the pure composition root; each named ADW
has one responsibility and emits evidence for the Object Debugger/n8n bridge.

The checked-in estimate is only a planning fixture: 13 GiB source binds, about
18 GB Docker storage, about 30 GiB installed, and 68 GiB free on Dad's latest
check. Actual use requires independently measured peaks and a safety margin.
The SSH fingerprint is known, but key authorization is currently absent.

Run offline:

```sh
python3 -m unittest adws.docker_migration.tests.test_migration
python3 -m adws.docker_migration.n8n_export
python3 -m json.tool adws/docker_migration/fixtures/sample_inventory.json >/dev/null
python3 -m json.tool adws/docker_migration/n8n_workflows/docker-migration.json >/dev/null
```
