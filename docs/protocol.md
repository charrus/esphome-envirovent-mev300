# EnviroVent MEV300 RF protocol — reverse-engineering notes

Experimental documentation of the single-button wireless remote used with an EnviroVent MEV300. CC1101-generated exchanges have successfully changed the physical fan from low to speed 2/boost and back to low, with corresponding RF replies.

This is an empirical implementation for one paired installation, not a complete protocol specification or universal replacement remote. Device-specific suffixes are masked below.

## Original remote hardware

The following identifiers were transcribed from owner-supplied photographs of the tested remote. They describe one hardware revision, not every MEV300 remote. The photographs themselves establish hardware markings, not RF packet semantics.

| Item | Recorded marking / observation |
| --- | --- |
| Battery | CR2032, 3 V coin cell |
| Battery-side board label | `PCBARFTRANSMI`; accompanying text `48/25 V3.6` |
| Component-side PCB | `PCBARFTRANSUNI`, `ISSUE E` |
| RF daughterboard | Marking appears to read `MRF89XAM8A`, `REV. 1`; Microchip logo and meandering PCB antenna |
| Main microcontroller | Atmel `ATTINY48`, separate from the RF module |
| Board option annotation | `IN FOR EF & IMPACT OUT FOR PIV-MIV OPTION` |
| Front assembly connection | Ribbon connector marked `CN1` |

`PCBARFTRANSMI` and `PCBARFTRANSUNI` are retained exactly as the two different supplied readings; they have not been silently normalized. The meaning of `48/25 V3.6` has not been established, so it is not presented as a decoded date or confirmed firmware version. Serial-like sticker values and chip manufacturing/traceability codes are deliberately omitted.

The faceplate has droplet and service/spanner symbols, three fan symbols and multiple indicator windows. These markings do not establish additional RF commands or a third decoded speed. The ATtiny48 model and the apparent MRF89XA-family module narrow the hardware investigation, but do not identify a standard protocol, checksum, pairing method or encoder configuration. Likewise, the board's PIV/MIV option annotation is a shared-design clue, not proof of cross-model or cross-brand interoperability.

For identification of another revision, record the front, non-identifying rear label information and, only if safely accessible, both sides of the **battery-powered remote**. There is no need to open the mains-powered ventilation unit. Redact serial numbers and other installation-specific identifiers before sharing photographs publicly.

## Radio and physical encoding

| Parameter | Observation / working implementation |
| --- | --- |
| Nominal RF band | 868 MHz; investigated around 868.3 MHz |
| Modulation | 2-FSK, approximately 200 kHz tone separation |
| Manchester half-cell | Approximately 415 microseconds |
| Clean lead-in | 24 alternating tone runs, approximately 830 microseconds each |
| Valid Manchester span | 76 consecutive bits: 24 alternating lead-in bits plus the 52-bit analysis window |
| Original request RF envelope | Approximately 65 ms, including startup and tail |
| Repeated-request spacing | Approximately 315 ms between equivalent request anchors |

The working decoder uses normalized Manchester `01 -> 1`, `10 -> 0`. The opposite bit convention complements the representation. Valid Manchester pairing does not independently establish the encoder's intended standard/differential interpretation.

**The familiar 13-hex-digit representation is a 52-bit analysis window, not a proven complete or byte-aligned packet.** Startup RF and a shortened terminal fragment lie outside the complete Manchester span. Neither the visible `00FF` pattern nor convenient hexadecimal grouping proves a synchronization word or byte boundary.

## Observed message families

```text
Request:         00FF0400xxxxx
Low reply:       00FFvv01xxxxx
Speed-2 reply:   00FFvv02xxxxx
```

These are masked analysis-window patterns, not directly transmittable examples:

- `xxxxx`: constant 20-bit suffix in the tested installation. An address or pairing identifier is plausible, but its meaning is not established from one installation.
- `vv`: variable reply field. Its meaning is unknown; RSSI/link quality is only a hypothesis.
- `01` / `02`: empirically correlated with low and speed 2/boost, respectively, in this representation.

No separate low and boost request payloads were observed: the same captured request waveform participates in both operations. No checksum/CRC or rolling-code mechanism has been validated. Negative checksum searches do not establish that integrity checking is absent.

## Stateful query/selection behavior

The observed control is not a simple replayed "boost packet":

1. A first interaction obtains a current-state-like reply.
2. A further interaction within the active selection window can advance the speed.
3. The returned state must be checked; successful transmission alone is not successful control.

An isolated first interaction preserved an already-selected speed 2 in controlled tests. However, the original remote also changed an automatic/sub-low condition when selecting low, so the first interaction should not be described as universally read-only.

The implemented absolute-target sequence is:

```text
Request target LOW or BOOST
  -> query train: at most two requests; stop further query requests on a reply
  -> strict reply already matches target: finish without another interaction
  -> strict reply reports opposite state:
       begin one selection train about 750 ms after local reply decoding
       send at most two requests; stop further requests on a reply
       confirm only if the strict returned state matches the target
  -> missing/partial-only query reply, late execution or contention: abort
```

The successful diagnostic transactions measured approximately 754–755 ms from local query-reply decoding to selection TX-ready. The 750 ms target and 950 ms late guard are implementation choices, **not a measurement of the protocol's full selection timeout**.

Observed reply preamble anchors were approximately 79–80 ms after the last request preamble anchor. This is **not** an 80 ms silent gap after transmission ends.

## CC1101 implementation notes

- Use FSK with the correct antenna path, deviation, bandwidth and RX/TX switching; frequency-only retuning is insufficient.
- The tested receive profile uses approximately 100 kHz deviation, 325 kHz RX bandwidth and 2409.64 chips/s.
- Carrier correction was calibrated empirically against the original remote. The successful local CC1101 setting was 868274769 Hz; this is not a universal protocol frequency or a substitute for calibrating another setup.
- Transmit the explicitly Manchester-coded GPIO waveform with CC1101 hardware Manchester disabled.
- TX-only modem sampling at 40 kbaud substantially reduced asynchronous sampling distortion. This is a CC1101 implementation setting, not the observed on-air information bitrate. Restore the receive rate before returning to RX.
- Preserve startup/tail measurements and compare physical RF edges, not only decoded bits. Matching a decoded analysis window does not prove an identical RF envelope.
- Use device-local timing for the selection interaction, not network log-arrival timestamps.

Reception uses the original strict recognizer first. A separately labelled partial-preamble fallback is allowed only within a bounded request-correlated window. Its 300 ms correlation gate is an engineering guard, not a measured protocol timeout; partial matches are not sufficient to authorize a speed-selection interaction.

## Home Assistant integration and safety

A native ESPHome speed selector exposes `Slow` and `Boost`, alongside a command-result sensor. State is published only from strict decoded replies, never optimistically from the requested option. There is no fabricated initial speed after boot and no automatic RF polling.

Each normal command is bounded to four request frames, with a ten-second cooldown and shared selection-sequence interlock. There are no blind transaction retries, pairing/reset operations or unknown payload mutations. Existing generic RF/IR proxies are retained; unrelated proxy clients are not globally arbitrated by this sequence.

The controller normally returns to its 433 MHz bridge profile. Consequently, the displayed speed is **last confirmed**, not continuous fan telemetry. The ventilation unit runs continuously; no true Off command has been established.

Both directions were physically confirmed using the diagnostic sequences. The production selector has passed host tests, full compilation, OTA and HA discovery, but its newly exposed command path had not yet received a separate live end-to-end test when these notes were prepared.

## Manufacturer control context

EnviroVent's [MEV300 technical data sheet](https://www.envirovent.com/media/ztjgbbar/env500-mev300-technical-data-sheet-v4.pdf) identifies `MEV300-W` and `MEV300FT-W` as wireless-remote variants. It specifies a **default 20-minute boost**, followed by a return to the commissioned trickle speed. This is manufacturer-documented operating behaviour, not an independently measured duration for the tested installation. It does not establish a timer field in the RF message, the owner of that timer, or the much shorter query/selection window. The ESPHome example does not implement a 20-minute return-to-slow timer.

The [Titon PIV L3 guide](https://products.titon.com/wp-content/uploads/2025/03/Titon_PIV_L3_DO5619_Iss01.pdf) documents a comparable status-first / next-press speed-selection interface, with trickle, medium, high, boost and auto indications. These are Titon-specific documented labels, not additional decoded MEV300 states. S&P OZEO/Ecowatt products also have multiple RF-control variants; matching a case or product-family name is insufficient to select a decoder.

## Compatibility and remaining work

- **MEV300:** physical low -> speed 2 -> low control demonstrated on one paired installation.
- **MEV160:** EnviroVent documents the same SWH-W-MEV controller for MEV160/MEV300; this implementation has not been tested on MEV160.
- **Titon PIV L3 Intelligent Remote Control and older S&P OZEO/Ecowatt RF remotes:** relevant shared-design candidates, but cross-brand packet compatibility remains unverified. Do not conflate older remotes with newer four-button variants.

Remaining unknowns include definitive packet boundaries/byte alignment, integrity checking, suffix/address semantics, the variable reply field, pairing, timer ownership and exact selection-window limits. A second independently captured installation would help distinguish invariant protocol fields from installation-specific values.

### Manufacturer references

- [EnviroVent MEV wireless controller: MEV160/MEV300](https://www.envirovent.com/product-details/mev-wireless-controller/)
- [Titon PIV L3 manual: status-first / next-press speed selection](https://products.titon.com/wp-content/uploads/2025/03/Titon_PIV_L3_DO5619_Iss01.pdf)
- [S&P OZEO E ECOWATT 2 family](https://www.solerpalau.com/en-uk/1127-ozeo-e-ecowatt-2)

These references establish product/control context, not a published RF packet specification or verified cross-brand interoperability. Capture evidence and host/on-air test results should remain separate from manufacturer claims.