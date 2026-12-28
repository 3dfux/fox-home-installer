# FOX Installer (experimental)

Local HA OS app for verified FOX frontend and scene installation. Install and
start the app, then open its Web UI (admin-only HA Ingress). No public port,
HA API, device control, automatic activation, or changes to dashboards.
Stop the app when finished.

1. Choose a trusted FOX development **runtime ZIP** and the separately supplied
   SHA-256, enter its exact version, and select Verify & stage ZIP.
   Alternatively configure a distribution repository in app options
   and fetch that exact release using the supplied SHA-256.
2. Select Activate to activate the staged runtime, or enter a previously staged
   version to roll back. Existing different loaders are never overwritten.
3. Choose the private scene runtime ZIP and its separately supplied SHA-256.
   The installer imports supported versioned relight-v3 graphics only. It will
   not replace a different existing scene or write the optional starter YAML.
4. In HA dashboard Resources register exactly one JavaScript module:
   /local/fox-core/fox-loader-development.js. Create a separate test dashboard,
   add a manual card and paste the starter supplied by the house pack (or the
   generic starter). Configure local entities visually. Reload after activation.

No credentials are required for offline ZIP upload. An optional private release
repository needs a scoped read-only Contents token, set only in app options.
Never put tokens in Lovelace, Git or URLs. The app maps the HA configuration
volume read/write; installer writes are restricted to its own www directories.
No live HA installation or container runtime verification has been performed.

Existing local app upgrades preserve their options: select operation "wizard"
in the Configuration tab and restart to open the UI. Legacy explicit
inspect/fetch/activate operations remain available, including stable channel.
Do not register stable and development loaders together.
