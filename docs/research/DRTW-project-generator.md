# DRTW: project manifest generator

This isolated package pins **Ajv 8.20.0** (JSON Schema 2020-12) and **esbuild 0.28.2**. Neither is installed into the Sentinel runtime or the root exporter package. Node 22 or newer is recommended for these development commands.

```sh
npm ci --ignore-scripts --prefix tools/project-generator-build
npm run build --prefix tools/project-generator-build
npm run check --prefix tools/project-generator-build
python tools/build_project_generator.py --check
node tests/test_project_generator.mjs --unit
```

`build.mjs` compiles `contracts/project-init.schema.json`, validates and embeds `examples/project/project.json`, bundles the required Ajv runtime helper into local ESM, and records deterministic SHA256 input/output hashes. `--check` compares a fresh compilation byte for byte. The Python check verifies committed inputs and artifact hashes without requiring Node during the ordinary documentation build. Build output is independent of the command's working directory.

Generated files are `site/assets/project-generator/{validator.js,contract.js,build-manifest.json,vendor-LICENSE.txt}`. Application files `app.js`, `model.js` and `generator.css` live beside them. Only these seven public assets are needed. `{{PROJECT_GENERATOR}}` on its own line in a public Markdown document opts that page into the module and stylesheet.

The browser uses native form controls generated from the canonical schema, a compiled validator, and explicit additional preparation checks. It does not fetch, persist or submit form values. No raw JSON import is offered. Copy uses the Clipboard API with a selected-text fallback; Download uses a local JSON Blob. Fleet files, filesystem boundaries/symlinks, mission dependencies, Git state and live telemetry still require the CLI and independent verification. Source declarations do not clone or fetch repositories.

## Reuse decision and evidence (2026-11-30)

The adoption order was existing Sentinel static documentation pipeline and canonical schema → native DOM/forms/Clipboard/Blob → established schema compiler. Registry metadata and installed source/license were inspected for the adopted dependencies. No popularity or security score is inferred.

| Candidate | Observed fit | Decision |
| --- | --- | --- |
| Ajv standalone, pinned 8.20.0 | MIT; explicit 2020-12 support and standalone output; compiles all authoritative constraints with no browser compiler | Adopt for validation; esbuild bundles its required helper |
| Native HTML controls, Clipboard and Blob | Existing browser platform; no framework dependency; semantic controls fit current docs design | Adopt for schema-derived presentation and export |
| Existing Python `jsonschema` | Already used by documentation checks, but not executable in a static browser without another runtime | Retain for repository checks, not browser execution |
| JSON Forms core 3.8.0 | npm metadata verified MIT; established form solution, but additional renderer/framework integration unnecessary for this bounded existing schema | Defer if forms grow beyond this product-specific generator |
| React JSON Schema Form 6.11.1 | npm metadata verified Apache-2.0; requires React >=18 and its utility package | Reject here: repository has no React runtime |
| Handwritten JSON Schema validation | Could miss const/oneOf/uniqueness/type semantics and drift from the authoritative contract | Reject; handwritten code only implements explicitly additional preparation checks |

Primary references: <https://ajv.js.org/standalone.html>, <https://ajv.js.org/json-schema.html>, <https://esbuild.github.io/api/#bundle>, <https://jsonforms.io/>, <https://rjsf-team.github.io/react-jsonschema-form/>. The locally bundled Ajv component's MIT license is included in `vendor-LICENSE.txt`; build dependencies and transitive versions/integrities are locked in `package-lock.json`. `npm audit` reported zero known advisories at verification time; this is not a general security guarantee.

The full browser test serves only the built `_site` on a task-owned ephemeral loopback port and closes it afterward. Browser checks are opt-in: set `SENTINEL_PLAYWRIGHT` (or `PLAYWRIGHT_MODULE`) to an installed Playwright module and optionally `SENTINEL_CHROME` (or `CHROME_PATH`) to a browser executable. Without those variables, `node --test tests/test_project_generator.mjs` runs the unit cases and explicitly skips the browser test; `_site` and Playwright are not required. It checks actual Download bytes, a controlled Clipboard adapter and denial fallback, nested validation, no form network/storage activity, keyboard error focus and 390-pixel reflow. Evidence is written under ignored `build/project-generator/`; no receiver, exporter or agent is started.
