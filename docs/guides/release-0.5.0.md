# Sentinel 0.5.0: upgrade and provenance

Release date: **2026-11-30**. This minor alpha release consolidates the dashboard, native evidence, UNH integration, project-owned entry and journal read optimization developed since 0.4.0. One public release preserves the actual development history without inventing intermediate publication dates.

## Upgrade an existing consumer

Obtain the reviewed wheel, verify its release checksum and install it in a separate project environment. Consumer service owners control adoption; package publication does not upgrade or restart running monitors. Python 3.11+ is required. OpenRig and the exact upstream exporter on Node.js 22/24 remain separate dependencies; the optional Git dependency in `package.json` does not install anything through pip.

Before the first open of an existing journal, make a consistent SQLite backup and preserve its configuration, exporter checkpoint and source instance. The receiver creates additive indexes, summary tables and an insert trigger inside one startup transaction. Original observation rows and public contract versions are preserved. Large journals require startup time and additional database, WAL and temporary-file space; see [journal migration and measured performance](../PERFORMANCE.md). Retention remains unimplemented.

Earlier receivers can continue appending compatible observation records after rollback because the trigger maintains the projections. Keep the complete journal and its configuration; do not manually remove projection tables or copy a live database without its WAL. Verify both observation replay and native evidence after adoption. This release is not a production-capacity certification.

The installed entry remains the default. Existing owned HTML entries should be compared with a newly materialized file before upgrade; materialization never overwrites a file. `--web-entry`, `--unh-overlay` and `--public-origin` remain explicit choices. No overlay or native collection starts merely because the package is installed.

## What remains compatible

| Surface | Contract |
| --- | --- |
| Observation/configuration and v1 API | 1.1.0; unchanged data semantics |
| Simulation | 1.0.0; separate and explicitly labeled |
| Optional combined snapshot | Additive v2 API, envelope 2.0.0 |
| Native evidence payload | 1.0.0; retained metadata with bounded coverage |
| Internal journal projection | Version 1; additive storage objects |

Native transport receipts do not establish immutable sender/receiver seat edges, reading or task completion. Health coverage can be partial. Project mission outcomes remain unsupported where no authoritative binding exists. No simulated activity fills evidence gaps.

## Development custody

These commits are preserved in the release ancestry. The dev versions were local candidates, not public registry releases.

| Checkpoint | Commit | Contribution |
| --- | --- | --- |
| Public 0.4.0 | `9b9222c6b34b39aa1379697951979208e55b774a` | Initial public alpha |
| dev1 | `120b3f4` | Shared packaged UI components |
| dev2 | `b15be2d` | Desktop composition and responsive flow |
| dev3 | `3bd8613` | Native evidence projections |
| dev3 follow-up | `99f09b3` | Populated panel layout |
| dev4 | `666642f` | Optional UNH overlay and loopback publication |
| dev5 | `e31d34d5e246b9de4f3ed1fac984d45bb9d3206c` | Evidence availability and provenance explanations |
| dev6 | `bd4579338dd3c8ce6d5fa8feafbaf36c6d77e6a2` | Project-owned actual HTML entry |
| Journal performance | `ae6840295d3d6b3c5b168e0343a700dfc0690234` | Indexed status, live reads and replay |
| Canonical integration | `84b6b8a` | Merge of UI/evidence and journal work |

The locally reviewed dev6 wheel had SHA256 `022fdf05dfe29073c79c78ca31138fc2c5575c7bd97657a1dcf756635e6cd345`. Its consumer adoption verified the actual browser and project-owned source; that evidence applies to dev6, not automatically to every 0.5.0 consumer. The dev5 wheel hash was `ce031eb83639189ad91b497aec191c055ee959433897ab0804323edfcdf0d376`. No missing candidate hashes have been reconstructed or claimed as historical artifacts.

The final tag binds the complete 0.5.0 source. GitHub release assets include the wheel, sdist, checksums and a provenance receipt containing the release commit and validation evidence. PyPI receives the same checked wheel and sdist. Those final artifact hashes are recorded after building, outside the source artifacts they describe.
