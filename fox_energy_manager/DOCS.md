# Observation-only pilot
1. Install the app from the FOX Apps repository; leave boot manual.
2. Enter the private release repository and an installation-specific,
   expiring, Contents: Read-only GitHub token. The app uses Supervisor's
   token internally for HA REST reads; no HA token needs to be entered.
3. Map four distinct sensors: grid import, grid export, actual battery
   discharge power (W/kW), battery SOC (%). Confirm their directional
   semantics, common grid scope, and actual device freshness. HA report
   time is only a freshness proxy; missing or stale data blocks allocation.
4. Adjust explicitly hypothetical demand, reserve, EV minimum (>0), start
   margin, dwell, max age and gap. These are simulation settings, not
   hardware limits or absolute device targets. Leave demanded watts at zero
   until you intentionally want to simulate them.
5. Set enabled true and start manually. Read the app Log. Stop to exit.
   A restart resets the EV gate; validated package cache can be reused.
   Logs are local and include measured power and hypothetical allocations.
No device service calls, API actions or state writes. The Supervisor token
has API privileges beyond read-only; the application's implemented path is
GET-only. Do not configure device automation from the outputs. HA app
build/install and real sensor behavior require a manual site pilot.
