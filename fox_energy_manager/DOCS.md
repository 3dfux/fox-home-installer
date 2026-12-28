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
No device service calls or API actions. Optional publish_status (default false) writes only the synthetic sensor.fox_energy_manager_shadow state; it never sends a hardware action. Do not attach automations to that state. If the entity already exists without the FOX owner marker, publication is refused. Stop the app to stop publication; old state expires in FOX dashboard and may remain in HA until restart. The Supervisor token
has API privileges beyond read-only; the application's observation path is
GET-only; optional status publication is confined to the synthetic entity. Do not configure device automation from the outputs. HA app
build/install and real sensor behavior require a manual site pilot.

Version 0.1.1: Enable publish_status only if you want the dashboard's
optional manager status. This writes a synthetic UI status, not a sensor
reading or hardware state. In FOX Home enable Energy planning (simulation)
and select sensor.fox_energy_manager_shadow under Controls. If Supervisor
rejects synthetic state publication, see the log; observations still work.
