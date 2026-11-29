# ESPHome EnviroVent MEV300

Experimental RF protocol notes and an ESPHome/CC1101 example for the **single-button EnviroVent MEV300 wireless remote**.

<img src="docs/images/envirovent-mev300-remote.jpg" alt="EnviroVent wireless remote with a central button and multiple status LEDs" width="420">

*EnviroVent single-button wireless remote.*

## Status

Computer-generated transactions have physically switched one paired MEV300 **low → speed 2/boost → low**, with corresponding decoded RF replies. The private working implementation uses a native Home Assistant speed selector and command-result sensor.

This repository contains a **sanitized example**, not the household firmware or a universal replacement remote. It deliberately excludes the tested installation's RF waveform and possible pairing identifier. The exported example must be configured with your own captured request before control can be tested on your installation.

- No credentials, private device identities or raw IQ recordings are included.
- Commands are disabled by default.
- No startup transmissions, automatic polling, pairing, reset or memory-wipe operations.
- No true **Off** control: the ventilation unit runs continuously.
- No claim of compatibility with every MEV300 revision or other manufacturers.

## What is known

| Property | Finding |
| --- | --- |
| Radio | 868 MHz-band 2-FSK; approximately 200 kHz tone separation |
| Encoding | Manchester-compatible, approximately 415 µs half-cells |
| Framing | 76 consecutive valid Manchester bits; the familiar 13-digit hex value is only a 52-bit analysis window |
| Command behavior | The same captured request participates in a stateful query/selection interaction |
| Returned states | `01` correlated with low; `02` with speed 2/boost |
| Integrity | Checksum/CRC and definitive byte alignment remain unresolved |

The first interaction obtains a current-state-like reply; a further interaction within the selection window can advance the speed. **Simply replaying an isolated request is not an absolute boost command.** The first interaction is not established as universally read-only in automatic operating conditions.

See **[docs/protocol.md](docs/protocol.md)** for framing, timing, CC1101 settings, evidence boundaries and remaining unknowns.

## Original remote hardware

Photo transcriptions of the tested remote identify an Atmel **ATtiny48** controller, an RF module marked apparently **MRF89XAM8A Rev. 1**, a **CR2032 3 V** battery, and a component-side PCB marked **`PCBARFTRANSUNI`, `ISSUE E`**. These identify one observed hardware revision, not a standard RF protocol or guaranteed compatibility with other remotes. See [hardware markings and interpretation limits](docs/protocol.md#original-remote-hardware) for the full non-identifying record.

### Internal photographs

Owner-supplied photographs of the tested remote. The battery-side identification sticker is redacted; image metadata has been removed from these published copies.

**Component side — RF module and main PCB**

<img src="docs/images/remote-pcb-components.jpg" alt="Remote component-side PCB with MRF89XAM8A RF module, PCB antenna and PCBARFTRANSUNI Issue E marking" width="600">

**Main controller — Atmel ATtiny48**

<img src="docs/images/remote-attiny48.jpg" alt="Close-up of the Atmel ATtiny48 controller on the remote PCB" width="420">

**Battery side — identification sticker redacted**

<img src="docs/images/remote-pcb-battery-redacted.jpg" alt="Remote battery-side PCB with CR2032 battery and the identification sticker fully covered" width="500">

## ESPHome example

**Setting up another installation?** Follow the separate **[Add your own MEV300 or investigate a Titon remote](docs/adding-your-own-remote.md)** guide. It covers private capture inputs, receive-only diagnostics, feedback checks and deliberately enabling MEV300 control. Titon has a separate investigation route; it is not claimed to be supported by this controller.

The example targets the **LilyGO T-Embed CC1101 / ESP32-S3 hardware configuration used during development**. Check the exact board revision, pin assignments, antenna switching and flash configuration before adapting it to other CC1101 boards. Sharing a radio chip does not establish wiring or RF-front-end compatibility.

Repository layout:

```text
examples/
  t-embed-cc1101.yaml
  secrets.example.yaml
packages/
  envirovent-mev300.yaml
docs/
  protocol.md
LICENSE
```

### Setup

1. Clone this repository and keep the `examples/` and `packages/` directory relationship intact.
2. Copy `examples/secrets.example.yaml` to **`examples/secrets.yaml`**. Supply your own network/API/OTA values as required by the example. Generate the API key with `openssl rand -base64 32`; do not use the placeholder or an all-zero key. Never commit this file.
3. Leave RF commands disabled while checking hardware configuration and receiver operation.
4. Capture your own original remote's **complete signed request pulse sequence in microseconds** and identify the expected reply suffix using the documented 52-bit analysis convention. In private `secrets.yaml`, `mev_request_pulses` is a **quoted C++ initializer string**, not a YAML sequence; the supplied `"{415, -415}"` is intentionally invalid. `mev_expected_suffix` is a quoted decimal or hexadecimal integer expression. Zero is rejected as an example placeholder, not claimed to be an invalid value in the actual protocol.
5. Do not manufacture a request by replacing the apparent address in someone else's packet: field boundaries and integrity checking are not fully understood.
6. Validate and compile the example before installing it. Only after configuring your own complete capture and suffix, explicitly enable commands by adding this at the example's top level:

   ```yaml
   substitutions:
     mev_commands_enabled: "true"
   ```

The public example uses a **dedicated MEV300 receive profile**. It does not include the private household implementation's shared 433 MHz lamp bridge, IR or Bluetooth functions. Its carrier setting is an empirically successful local value, not a universal protocol constant; calibrate your own hardware as described in the protocol notes.

For the ESPHome CLI, the configuration entry point is:

```sh
esphome config examples/t-embed-cc1101.yaml
esphome compile examples/t-embed-cc1101.yaml
```

For Device Builder, copy the package to `packages/envirovent-mev300.yaml` beneath your ESPHome configuration directory, put the example YAML at the directory's top level, and change its local package include from `../packages/envirovent-mev300.yaml` to `packages/envirovent-mev300.yaml`. Put your private `secrets.yaml` alongside that top-level configuration. Validate this layout before uploading. Do not replace an existing household controller configuration blindly.

The supplied short pulse placeholder is deliberately **not a valid request**. It is for configuration/build validation, not an example pairing code or an instruction to transmit random pulses. The implementation must reject it even if commands are enabled accidentally.

## Control and feedback

A normal command performs a fresh bounded query before selecting a target:

1. Query with at most two requests, stopping further query requests on a reply.
2. If a strict reply already reports the requested speed, finish without another interaction.
3. Only a strict opposite-state reply permits the further selection train, with at most two requests.
4. Missing or partial-only query replies, late execution or contention abort the selection interaction.
5. Report confirmation only from the returned target state—not from the requested option.

Each command is limited to **four RF frames**, with a **ten-second cooldown** and a shared sequence interlock. There are no blind transaction retries. These bounds are implementation safeguards, not a complete model of the appliance's protocol timers.

Speed means **last confirmed**, not continuous telemetry. The private shared-radio bridge normally returns to its 433 MHz duties; no continuous monitoring guarantee is made. Partial-preamble matches are diagnostic candidates and must not authorize a speed change. A service-call acknowledgment alone is not physical fan confirmation.

## Verification boundaries

Keep these claims separate:

- **Private installation:** both diagnostic speed transitions were physically confirmed, with matching strict decoded replies.
- **Private production selector:** host tests, full firmware compilation, OTA and Home Assistant discovery were verified; its newly exposed command path had not received a separate live end-to-end test when the protocol notes were prepared.
- **Public sanitized example:** its configuration/build/test results do not establish compatibility with another paired installation. Do not describe the exported file as the exact physically tested firmware.

No sample Wi-Fi/API secrets or test-only build keys should be used for a real installation.

## Related devices

EnviroVent documents the same SWH-W-MEV controller for **MEV160 and MEV300**, but this implementation has only been physically tested on MEV300. **Titon PIV L3 Intelligent Remote Control** and older **S&P OZEO/Ecowatt RF** remotes are relevant shared-design candidates; cross-brand packet compatibility is not established. Newer four-button remotes must not be conflated with the older designs.

## Validation and tests

The complete sanitized example was schema-validated and fully compiled with **ESPHome 2026.10.1**. Hardware-free checks execute the YAML control actions and receiver/transmitter callbacks in a C++ host harness, including disabled/placeholder rejection, both directions, same-target/no-toggle, partial and missing replies, timing, cooldown and per-command budgeting. These are software tests, not public-example on-air acceptance.

With Python 3.13 and `g++` available:

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python tools/validate_example.py
python tools/validate_example.py --compile
```

The validation tool copies the example into a disposable directory and creates random **build-only** API credentials there. It never reads your real `secrets.yaml`, uploads firmware, or sends RF commands. GitHub Actions runs the same checks and a full compile with read-only repository permissions.

Expected build warnings include the board's GPIO3 strapping pin and ESPHome's recommendation to use encrypted OTA instead of the example's OTA-password configuration. Do not remap factory wiring just to silence the strapping-pin warning.

## Contributing

Useful contributions include independently captured message/timing analyses from a second paired installation, hardware-revision details, and tests of packet boundaries, integrity fields or reply semantics. Preserve bit counts and leading zeros; distinguish physical button presses, RF frames, transactions, candidate replies and observed appliance changes.

Do not post Wi-Fi/API credentials, household identifiers, unreviewed device photos or replayable RF captures without the owner's permission. Do not test unknown pairing/reset commands against installed ventilation equipment.

## License and attribution

Project-authored code and documentation are available under the **[MIT License](LICENSE)**. ESPHome, its dependencies, manufacturer documentation and other third-party materials retain their own licenses. Manufacturer documents are linked, not relicensed or redistributed here. EnviroVent, Titon, Soler & Palau and LilyGO names identify hardware; this project is not affiliated with or endorsed by those manufacturers.
