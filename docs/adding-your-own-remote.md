# Add your own MEV300 or investigate a Titon remote

This guide separates **setting up a second MEV300 installation** from **investigating an unverified Titon remote**. There is no automatic learning or pairing wizard in this repository.

The project has physically controlled one paired MEV300 installation. You must supply your own complete captured request and observed reply suffix. **Titon PIV L3 support has not been demonstrated**: a similar case, radio chip or status-first interface does not make the MEV300 controller safe to use unchanged.

## Choose your route

| Your equipment | Route |
| --- | --- |
| MEV300 with its original working wireless remote | Follow the MEV300 steps below, beginning with reception only. Another hardware revision may still differ. |
| Wired-only MEV300 | Stop: this guide does not add an RF receiver to the appliance. |
| Titon PIV L3 with Intelligent Remote Control | Follow the separate [Titon investigation](#titon-investigation-reception-only-until-verified) section. Do not enable the MEV300 speed controller. |
| Other Titon, S&P OZEO/Ecowatt or unidentified remote | Identify the exact model and radio first. No compatibility is promised. |

## 1. Identify and prepare

You need:

- Your own ventilation system and its already-working original remote. The example does **not** pair a new remote or recover an unknown pairing identity.
- Python 3.13 is recommended for the pinned test environment; `g++` is needed for the hardware-free C++ checks.
- A compatible ESPHome/CC1101 controller with an RF front end and antenna appropriate for the observed band. The supplied configuration is for the **LilyGO T-Embed CC1101 / ESP32-S3** used during development; check your exact revision before flashing.
- An SDR covering the relevant band is strongly recommended for identifying complete bursts, carrier/modulation and distinguishing requests from replies. An RTL-SDR is a receiver, not a transmitter.
- A way to observe the actual appliance safely during later tests. A successful log message or an LED alone is not physical fan confirmation.

Record the appliance model, remote model, PCB revision, radio marking and battery type. See the [hardware photographs](../README.md#internal-photographs) and [recorded markings](protocol.md#original-remote-hardware) for comparison. Open only the battery-powered remote if safely accessible; there is no need to open the mains-powered fan. Keep serial numbers and identification barcodes private.

Back up any existing controller configuration and keep the original remote usable. Do not overwrite an unrelated household RF bridge with this example without adapting and preserving its existing functions.

## 2. Prepare a private MEV300 configuration

Create a checkout and a private Python environment:

```sh
git clone https://github.com/charrus/esphome-envirovent-mev300.git
cd esphome-envirovent-mev300
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-test.txt
cp examples/secrets.example.yaml examples/secrets.yaml
openssl rand -base64 32
```

If you already cloned the repository, start with environment creation instead of cloning again. These shell commands use a POSIX shell; activate the equivalent virtual environment on Windows.

Edit `examples/secrets.yaml` locally:

| Secret | What to supply |
| --- | --- |
| `wifi_ssid`, `wifi_password` | Your own network credentials. |
| `api_encryption_key` | The random base64 key you just generated, not a placeholder or all-zero key. |
| `ota_password` | A unique OTA password. |
| `mev_request_pulses` | Leave the supplied non-frame placeholder during initial reception. Replace only after identifying your own full request. |
| `mev_expected_suffix` | Leave the supplied zero placeholder until you have independently decoded your installation's suffix. |

Keep this file beside `examples/t-embed-cc1101.yaml`. It is gitignored; do not paste it into an issue or commit it. RF pulse arrays and reply suffixes may contain installation-specific identity even when they are not passwords.

Leave `mev_commands_enabled` false. In **your local example configuration**, add the following top-level settings to collect raw receiver output. Replace the existing `logger: level: INFO` block with this logger block; do not create a duplicate logger key. `!extend` merges the raw dumper into the package's existing receiver instead of creating another receiver on the same pin.

<!-- capture-overlay -->
```yaml
substitutions:
  mev_commands_enabled: "false"

logger:
  level: DEBUG

remote_receiver:
  - id: !extend rf_rx
    dump: raw
```

This is a **local diagnostic overlay**, not an additional package to publish with your private capture. The raw dumper works independently of the decoder's suffix filter. With the suffix still zero, the absence of `Candidate frame=...` messages is expected and does not prove absence of reception. Do not remove the suffix checks to make the selector accept arbitrary traffic.

Validate and compile before installing on your own controller:

```sh
esphome config examples/t-embed-cc1101.yaml
esphome compile examples/t-embed-cc1101.yaml
```

For initial USB installation, select the correct serial port and use ESPHome's normal upload process. Flash only the intended controller. Once installed, observe its logs:

```sh
esphome logs examples/t-embed-cc1101.yaml
```

The receiver/transmitter pin assignments and antenna-control outputs in the example are hardware-specific. Do not copy them to another board based solely on its use of a CC1101. The local `868.274769MHz` carrier setting is an empirical calibration value, not a universal MEV300 constant. Consult the [radio notes](protocol.md#cc1101-implementation-notes) before changing RF settings. A wrong carrier or receiver profile can hide valid transmissions.

For ESPHome Device Builder rather than the CLI, follow the [alternative file layout](../README.md#setup). Its local include and secrets locations differ from the repository layout. Apply the same disabled-command diagnostic overlay to that top-level configuration.

## 3. Capture your original remote — no computer RF commands yet

1. Establish that the original remote still operates the fan normally.
2. Start a bounded receive-only recording and record its settings and start/stop times. Check available recording space first.
3. Record several **separate, clearly labelled single presses**, leaving enough time for the remote's active indication/selection session to expire between them. Do not assume the default boost duration is this selection timeout.
4. Separately record a normal multi-press speed change. Note each physical press, the remote indication and the fan's actual starting and ending behaviour.
5. Obtain examples starting from slow and from boost. Label automatic/humidity-driven operation separately from manually selected slow.
6. Preserve complete raw logs and, if available, IQ plus sample-rate/frequency metadata. A log can wrap a single burst over several lines: reassemble the burst before interpreting it. Distinguish a press, repeated requests and a reply.

Pressing the original remote can change ventilation settings even though the computer is receive-only. Keep the recording under your control; do not leave the fan in an unintended setting.

For this observed MEV300 protocol, the reference is approximately 868.3 MHz, 2-FSK with 200 kHz tone separation and 415 microsecond Manchester half-cells. Confirm those observations for your hardware, rather than assuming a decoded hex substring proves compatibility. See [physical encoding](protocol.md#radio-and-physical-encoding).

## 4. Derive your private request and reply suffix

This is an analysis step, **not an automatic learn function**. The repository does not currently ship a raw-log-to-request extraction CLI. If you cannot establish the following from your captures, stop before enabling commands and request help with a sanitized description of the evidence.

### Complete request waveform

Identify a complete **original-remote request**, not a fan reply, noise burst, combined request/reply exchange or a single wrapped log line. Preserve the signed microsecond pulse sequence, including its measured lead-in and tail. Positive and negative durations represent the demodulated receiver levels; they are not carrier frequencies. Check polarity against the decoder and compare repeated captures before using a received waveform as a transmit input: receiver duty distortion can require further analysis.

Store the complete request in `mev_request_pulses` as a **quoted C++ initializer string**: opening brace, comma-separated signed integer durations, closing brace. Do not use a YAML list. The supplied `"{415, -415}"` is deliberately too short and must not be used as a real request. Do not reconstruct a request by editing an apparent address in another person's waveform or by transmitting only the displayed hex analysis window.

### Expected suffix

For matching MEV300 captures, the empirical **52-bit analysis window** is displayed as 13 hex digits:

```text
Request:       00FF0400xxxxx
Slow reply:    00FFvv01xxxxx
Boost reply:   00FFvv02xxxxx
```

These are masked patterns, not valid packets. `xxxxx` is the last five hex digits in this specific decoded representation, corresponding to the observed 20-bit suffix. Confirm it is consistent across your request and multiple replies; do not derive it from a sticker, MAC address or the last five characters of a raw pulse dump. Its meaning as a pairing identifier remains unproven.

Set `mev_expected_suffix` to a quoted hexadecimal integer string beginning with `0x`, using your observed five hex digits. Do not enter the literal `xxxxx`. The transmit guard rejects the example value zero; that is a conservative implementation restriction, not proof that a genuine protocol suffix cannot be zero. If your measured suffix is zero, stop and request review instead of inventing a nonzero value.

A recognizable suffix alone is insufficient: confirm strict decoding of both returned states and their physical meaning. The checksum and final byte alignment remain unresolved. In particular, the variable `vv` field must not be assumed to be a checksum or signal-strength value.

## 5. Check feedback with transmission still disabled

After entering your privately derived values, validate, compile and update only your controller. Leave the command substitution false.

Use the **original remote** and check:

- The logs identify strict `Candidate frame=...` replies with state 1 or 2, consistent with physical observations. Request candidates are not appliance state confirmation.
- The `Last-confirmed fan speed` select reflects strictly decoded replies as `Slow` or `Boost`.
- Partial-preamble messages remain labelled diagnostic; they do not establish compatibility or authorize a speed change.
- No automatic computer transmissions or fabricated initial speed appear. `Unknown` after boot or before a valid reply is acceptable.

No matching reply? Stop and check the suffix convention, carrier calibration, antenna path, modulation, complete burst boundaries and polarity. Do not compensate by disabling address/field guards or blindly replaying the capture.

The public example is a dedicated MEV300 receiver. This differs from the private shared-radio installation described in the protocol notes, which normally returns to 433 MHz. In either case, treat the displayed speed as **last confirmed**, not guaranteed continuous physical telemetry.

## 6. Explicitly opt in to bounded MEV300 control

Only proceed after the receive-only checks pass and you can observe your own appliance. Keep the original remote available and test one command at a time, without an automation sending competing requests.

In your local top-level configuration, change the existing substitution to:

```yaml
substitutions:
  mev_commands_enabled: "true"
```

Remove the temporary `remote_receiver` raw-dump overlay and restore `logger` to INFO when you no longer need private capture logging. Keep the package's original decoder and suffix checks intact. Validate and compile again, then deliberately upload the configuration to your controller.

Add the controller through Home Assistant's ESPHome integration, using your own API key. Select the device's **Last-confirmed fan speed** entity; entity IDs depend on your device name and HA naming history, so do not copy the developer's household entity IDs.

Acceptance checks, with at least the ten-second cooldown between commands:

1. From an independently observed slow baseline, select `Boost` once. Observe the result sensor, strict returned state and actual speed increase.
2. Select `Boost` again once while already in boost. Confirm no unintended speed change. This is not guaranteed to be RF-silent: the controller still queries the current state.
3. Select `Slow` once and independently confirm the return to slow.
4. Select `Slow` again once while already slow and confirm no unintended change.

Each command is bounded to four request frames; that is a safety limit, not a promise that four frames are needed or an unlimited testing allowance. A failure, missing reply or partial-only reply is a reason to stop, retain logs and diagnose—not to loop or automatically retry. Feedback publication must agree with physical observation before adding automations.

There is no demonstrated Off command. The controller's `Slow`/`Boost` options are not a percentage-speed scale. EnviroVent documents a default 20-minute boost for wireless variants, but this example does not implement or verify that timer; see [manufacturer context](protocol.md#manufacturer-control-context).

To disable future controller commands, change `mev_commands_enabled` back to false and compile/upload that configuration. Editing YAML alone does not change running firmware. Keep existing fan automations disabled during troubleshooting.

## Titon investigation: reception only until verified

These instructions apply specifically to **investigating a Titon PIV L3 Intelligent Remote Control**; other Titon products need their own identification. The [Titon manual](https://products.titon.com/wp-content/uploads/2025/03/Titon_PIV_L3_DO5619_Iss01.pdf) describes a status-first/next-press interface, but that does not prove the same radio packet format.

1. Identify the exact remote and appliance revisions. Record the radio chip and non-identifying PCB markings if safely accessible.
2. Determine the carrier, modulation and timing using a suitable SDR. Start with passive observation, not the MEV300 transmitter's settings as assumed facts.
3. Record isolated original-remote interactions and normal state changes, as above. Label **trickle/small, medium, high, boost and auto** separately according to your exact manual and observed indications; do not map them to MEV300 states 1 and 2 by guesswork.
4. Compare complete framing, Manchester timing/polarity, request/reply direction, invariant fields, varying fields and state semantics against the [MEV300 findings](protocol.md). A shared radio module, approximate frequency or `00FF` pattern is not enough.
5. If physical settings appear to match, the disabled-command raw-dump overlay may help collect CC1101 receiver logs. A need to retune or change timings is a receiver adaptation, not completed Titon support.
6. Submit a sanitized compatibility report for review before attempting computer control. Additional decoder/state-machine work may be required even if some packets resemble MEV300 traffic.

**Keep `mev_commands_enabled: "false"` for Titon.** The current controller recognizes only the observed MEV300 states and assumes its particular query/selection interaction. Do not enable it solely because it emits candidate decodes. There is no supported recipe here for pairing, cloning an identity, switching extra Titon modes or selecting a boost duration.

A useful report includes exact product/revision, radio settings, measured timing, counts of physical presses/requests/replies, redacted frame patterns, how each state was physically verified, and the limits of your observation. Do not upload credentials, full identities, unredacted label photos or replayable paired captures without explicitly deciding to disclose them. Preserve original evidence privately; redact copies rather than altering the originals.

## Validation is not compatibility

```sh
python -m unittest discover -s tests -v
python tools/validate_example.py
python tools/validate_example.py --compile
```

These checks exercise software and build the sanitized example with disposable secrets. They do **not** load your real secrets, test your private waveform, pair a device, upload firmware or send RF. A successful build is not appliance acceptance. See the [verification boundaries](../README.md#verification-boundaries).

### Further references

- [ESPHome raw receiver logging](https://esphome.io/components/remote_receiver/)
- [EnviroVent MEV wireless controller](https://www.envirovent.com/product-details/mev-wireless-controller/)
- [Protocol findings and manufacturer references](protocol.md)
