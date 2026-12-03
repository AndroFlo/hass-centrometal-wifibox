# Centrometal WiFi-Box — local Home Assistant integration

Home Assistant integration that talks to a Centrometal boiler fitted with a **CM WiFi-Box**
**through your own MQTT broker** (e.g. the Mosquitto add-on), so the boiler keeps reporting
to — and obeying — Home Assistant **even if the Centrometal cloud (`portal.centrometal.hr`)
is unreachable**.

The WiFi-Box already speaks MQTT — that is how it talks to the cloud — but in a proprietary
Centrometal dialect (topics `cm.inst/cm.srv`, a `_sync` handshake, `B_*` payloads, every
message signed), not generic MQTT with Home Assistant discovery. This integration acts as a
**client of your MQTT broker** and plays the part of the Centrometal server: it answers the
box's handshake, acknowledges its pings and alarms, pulls values, sends commands, and turns
each raw code into a Home Assistant entity. It is part of the same ecosystem as
[`hass-centrometal-boiler`](https://github.com/AndroFlo/hass-centrometal-boiler) (the cloud
integration) and reuses the same raw codes, so the same boiler reads the same way.

Target boiler: **BioTec Plus** (`biopl`).

## How it works

```
CM WiFi-Box ──MQTT──► your broker (Mosquitto) ◄──MQTT── this integration (HA)
                                                    subscribe cm.inst.<product>.<serial>
                                                    publish   cm.srv.<product>.<serial>
```

1. The box connects to your MQTT broker (see **Requirements**) and publishes to
   `cm.inst.<product>.<serial>`; it subscribes to `cm.srv.<product>.<serial>`.
2. This integration (an MQTT client, `dependencies: ["mqtt"]`) subscribes to the box's topic.
3. It answers the box's `_sync` handshake, then asks for every value (`REFRESH`) and the
   counters (`RSTAT`). The box also pushes changes on its own; `RSTAT` is repeated every
   minute and `REFRESH` every ten minutes.
4. It acknowledges the box's `PING` and its error/warning codes, as the cloud does.
5. Each raw code becomes a push sensor (`local_push`); the switch and button send commands.

### Message signature

Every message carries a `_sign`: the HMAC-SHA1 of the compact JSON of the other fields, keyed
with the box's **MQTT password** followed by the end of a constant found in the box firmware
(the same for every box). This was reverse engineered by
[scr34m](https://github.com/scr34m/centrometal-wifibox) — many thanks. The integration signs
everything it sends and checks every message the box sends: the **WiFi-Box Signature**
diagnostic sensor reads `verified` once the box's own messages match the configured password,
which tells you commands will be accepted. `mismatch` means the password is wrong.

## Entities

| Entity | What it does |
|---|---|
| One sensor per raw code (`B_*`, `C1B_*`, `CNT_*`…) | Values; unmapped codes appear as disabled `{?} <code>` sensors |
| **Boiler Switch** | `CMD 1` / `CMD 0`; its state follows `B_STATE` (`OFF` = off) |
| **Pellet Mode** button | `SCCMD 1`: wood → pellets (there is no remote command back to wood) |
| **Alarm** sensor | Last error/warning code reported by the boiler, `OK` once cleared; appears with the first alarm |
| **WiFi-Box Signature** sensor | `verified` / `mismatch` / `unknown` (diagnostic) |

Heating-circuit switches are not available locally: the cloud identifies circuits by an index
from the web-boiler.com configuration that the box itself does not report.

## Requirements

- An **MQTT broker configured in Home Assistant** (e.g. the Mosquitto add-on + the MQTT
  integration). This component is a client of it.
- The WiFi-Box must reach that broker. Because the box always connects to
  `portal.centrometal.hr:1883`, you must, on the network the box uses:
  1. **Redirect DNS** for `portal.centrometal.hr` to your MQTT broker host (router local DNS,
     AdGuard/Pi-hole, `dnsmasq`…).
  2. Let the broker **accept the box's login**: client id / username = the box serial, plus
     the box's password. Create that user in Mosquitto (add-on: *Configuration → Logins*).
     The box publishes to `cm.inst.#` and subscribes to `cm.srv.#`; if your broker uses ACLs,
     allow both.

No port conflict here: the box connects to your existing broker on 1883 — this integration
never opens a listening socket.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → *Custom repositories*.
2. Add `https://github.com/AndroFlo/hass-centrometal-wifibox`, category **Integration**.
3. Install *Centrometal WiFi-Box (local)* and restart Home Assistant.

### Manual

Copy `custom_components/centrometal_wifibox` into your HA `config/custom_components/` folder
and restart.

## Configuration

Settings → Devices & Services → **Add Integration** → *Centrometal WiFi-Box (local)*.
Enter a name, the **WiFi-Box serial** (e.g. `XXXXXXXX`), the box's **MQTT password** and the
**boiler type** used in the topic (`biopl` for BioTec Plus). Then set up DNS + broker access as
above; sensors appear after the first value dump. To change the password later: the
integration's ⋮ menu → *Reconfigure*.

Upgrading from 0.1.x: the optional captured `_sign` is gone, and Home Assistant asks for the
box password (a *re-authentication required* notification) before the integration starts again.

Unmapped raw codes show up as disabled `{?} <code>` sensors — enable them to discover new
values, and they can then be added to `codes.py`.

### Finding the WiFi-Box serial

It is an 8-character hexadecimal string (digits and `A`-`F`). Where to read it:

- **The boiler's *Information* menu** — on the CM controller, open the *Information* menu and
  scroll to the WiFi-Box entry: it shows the module's id. This is the authoritative source,
  since it is the box reporting its own identifier.
- **The web-boiler.com account or the Centrometal app** — the boiler is listed by serial. This
  is also the name you registered the box under.
- **The cloud integration, if you already run it** —
  [`hass-centrometal-boiler`](https://github.com/AndroFlo/hass-centrometal-boiler) names each
  device `Centrometal Boiler <model> <serial>` (Settings → Devices & Services → *Centrometal
  Boiler* → the device), and every entity's unique id is `<serial>-<parameter>`.
- **The sticker** — on the WiFi-Box itself, or inside the boiler's control panel door where the
  module is fitted. Depending on the batch it is labelled *SN*, *Serial* or *ID*.

Failing all of that, read it off the network: the box authenticates to the broker with its
serial as **client id and username** (the password is separate, see below). A broker it
tries to reach logs that client id on connection, so pointing its DNS at your Mosquitto and
watching the log reveals the serial even if you have it written down nowhere:

```bash
# Mosquitto log, box connecting
grep -i "new client connected" /var/log/mosquitto/mosquitto.log
```

The same serial appears in the MQTT topics themselves (`cm.inst.biopl.<serial>`), so
subscribing to `cm.inst.#` on your broker shows it too.

### Finding the WiFi-Box MQTT password

It is the password the box sends when it logs in to the broker (8 characters, e.g. letters and
digits). Ways to get it:

- **While the box still talks to the cloud**, read its login: MQTT on port 1883 is not
  encrypted, so a capture on a machine that sees the box's traffic shows it (router, HA host
  in the path, mirrored switch port):

  ```bash
  sudo tshark -i any -f 'tcp port 1883 and host <box-ip>' -Y 'mqtt.msgtype == 1' \
      -T fields -e mqtt.clientid -e mqtt.username -e mqtt.passwd
  ```

- **Through the box's serial console**: the `idpass` command prints the id, user and
  password (see scr34m's
  [reverse-engineering notes](https://github.com/scr34m/centrometal-reverse-engineering)).

Treat it as a secret: with the serial, it is all it takes to send commands to your boiler.

## Debugging

```yaml
logger:
  logs:
    custom_components.centrometal_wifibox: debug
```

Every message is logged (`box->` inbound, `-> box` outbound). The log also says whether the
box's signature matches the configured password.

## Status and limits

- Signature, handshake and commands follow scr34m's working implementation, which runs on a
  Cm Pelet-set (`cmpelet`). The WiFi-Box is the same on a BioTec Plus, so the same key is
  expected; the **WiFi-Box Signature** sensor confirms it on your installation.
- `SCCMD` (pellet mode) is the command the cloud integration uses; it has not been checked yet
  against the box directly.
- Not done yet: heating-circuit switches, schedules (`PRD`/`PWR` tables).

## License

MIT — see [LICENSE](LICENSE).
