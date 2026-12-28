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

## Online development updates (0.3.0)
Use a separately trusted **private distribution repository**, with a
`catalog.json` in its main branch and verified generic ZIPs under `releases/`.
Create a fine-grained, expiring read-only credential restricted to this repository
(Contents: Read only). Prefer a separate service identity where available; do not
use a broad/classic personal token or your main development repository. Enter
repository and token only in local HA app Configuration, save and restart.
No token is needed for offline use. The installer does not store tokens in www,
expose them to its browser UI, or print them. Never share credentials in chat.
GitHub fine-grained token access for outside collaborators can be limited;
if a scoped credential is unavailable, continue with offline ZIPs.

Open Web UI, check for updates, select a release and Download & verify.
The catalog is trusted via the configured repository and HTTPS; SHA-256 matches
the catalog entry and each runtime member is verified. It is not a digital
signature or an independent source of trust. Select a verified local version and
Activate / rollback. Refresh the HA dashboard afterward. No house assets, profile
or resource registration is changed. The previous manual release operation
remains for legacy GitHub release assets. No automatic downloads or activation.

## Online house graphics (0.4.0)
A separate, private house repository contains its own asset-catalog.json and
immutable versioned scene chunks. Set asset_repo and asset_token (Contents:
read only, limited to that house repository) in app Configuration. If a
single scoped token covers both distribution and that house, asset_token can
be left blank; asset_repo must still be explicit. Save and restart.
In the Web UI choose Check private house catalog, select the version and
Download & install graphics. Downloads occur on HA, not the phone. The
catalog, each chunk, the complete ZIP and each scene member are checked.
Copy the supplied starter into a new card; existing cards and scenes are
not changed. Offline scene ZIP remains available. Do not share household
repositories or tokens between households.
