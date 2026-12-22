# Test log

## 2026-12-19: outside path, test server → Linphone → my phone

Setup: a test server on the home network, behind the same router as HA. Linphone
accounts: `smithhouse` (house) and `dad.smith` (test). Phone: an Android phone,
LinphoneAndroid 6.2.12, a filtering VPN app on, mobile data (Wi-Fi off), app in the
background, screen locked.

| # | Caller on the test server | Call setup | Audio | Result |
|---|---|---|---|---|
| 1 | Python SIP ping | UDP, TLS | none | Server answers on UDP 5060; TLS 1.3 works on 5061 with a valid certificate |
| 2 | baresip 1.0 | UDP | plain G.711 | Push woke the phone, which rejected the call (`488`): Linphone accounts default to `media_encryption=srtp` with `media_encryption_mandatory=1` |
| 3 | baresip 1.0 | TLS | SRTP | Rang and was answered. Media went via Linphone's relay `176.31.149.179`. baresip 1.0 can't route to the `sips:` Record-Route, so it couldn't acknowledge and dropped the call |
| 4 | baresip 1.0 | UDP | SRTP | Phone answered, but its "answered" message never reached the test server |
| 5 | baresip 1.0 | TCP | SRTP | Same as 4: the phone showed a running timer, the test server never got the "answered" message |
| 6 | **Asterisk 20.11.1** (Alpine, Docker) | **TLS** | **SRTP** | **Pass.** Rang with the app closed; beeps heard on the phone; house recorded my voice (12 of 18 s with sound); clean hang-up |

Idle footprint of the Asterisk test container (registered, no call): 67 MB image,
14 MB memory, 0.3% of one CPU core.

Lessons:
- Use TLS between the house and Linphone. UDP and TCP lost the phone's answer.
- The house side must offer SRTP, or each phone needs "encryption mandatory" switched off.
- Linphone push and audio work through a filtering VPN app on mobile data.
- No ICE, STUN, TURN or router change is needed: Linphone's server relays the audio.

## 2026-12-19: Echo → Asterisk → Linphone → my phone

Setup: an Echo 2 (hassmic 2026.12.16.165609) with the Phone (SIP) plugin
v1; Asterisk on the test server (Docker) with one shared `satellites` login and the family list
entry `dad` → `dad.smith`; phone as above.

| # | What | Result |
|---|---|---|
| 1 | Echo signs in to Asterisk on UDP 5060 | Failed at first: the test server's firewall (`ufw`) dropped it. Pass once UDP 5060 and RTP 10000–10100 were allowed from the home network |
| 2 | HA action `esphome.<echo>_p3_sip_call`, `number: dad`, Asterisk on 5060 | Failed. The plugin logged `send: Operation not permitted` for every INVITE; REGISTERs worked. Not the Echo's iptables (no DROP counters) or SELinux (no denials) or seccomp (identical send for both). Cause: the Echo kernel's built-in `nf_conntrack_sip` helper (auto-assigned on port 5060) drops the INVITE, which carries SDP |
| 3 | Same, with Asterisk's satellite port moved to **5062** | **Pass.** Phone rang; two-way audio through the Echo. Echo leg plain G.711 A-law (`RTP/AVP`); Linphone leg SRTP (`RTP/SAVP`) |
| 4 | Calling `smithhouse` from Linphone (outgoing-only check) | **Pass.** Asterisk ran `Hangup(21)` in `from-linphone` and answered `403 Forbidden`; the Echo stayed silent. (Linphone shows a confusing "another call connecting" message for the refusal) |

| 5 | Forged caller: INVITE to `smithhouse` claiming `dad.smith@sip.linphone.org`, no password (from the test server) | Linphone answered `407`: never reached the house. Own-domain names can't be forged |
| 6 | Forged caller: INVITE to `smithhouse` claiming `dad.smith@example.com` | **Passed on** to Asterisk (refused there only because it wasn't encrypted: `488`). The inbound family check must match the full address, domain included |

| 7 | Family calls in (`dad.smith` → `smithhouse`), phone on **mobile data (IPv6)** | Echo rang and answered, but Asterisk never got the phone's ACK: it resent its 200 OK, then hung up the call itself (~30–40 s). Phone → house audio stopped after ~11 s |
| 8 | Self-call: house → Linphone → house (both IPv4) | ACK arrived; call held |
| 9 | Family calls in, phone on **home Wi-Fi (IPv4)**, filtering VPN app on | **Pass.** ACK arrived, audio steady both ways for 1½ min+, no loss |
| 10 | Family calls in, **mobile data with Linphone's IPv6 switched off** | **Pass.** Phone came in over carrier IPv4; ACK arrived; audio steady both ways 1 min 20 s+ |
| 11 | Echo calls phone (HA action), mobile data, IPv6 off | **Pass.** Audio steady both ways on both legs, 1½ min+ |

| 12 | The **z-voice Call app installed in HA** from the GitHub repository; Echo pointed at HA's IP | Echo signed in (`Phone line: registered`); Echo → phone call worked |
| 13 | Echo → phone, phone on **home Wi-Fi**, app Debug on, hang up on the phone | Audio both ways for the whole call (5,593 packets), but the phone's hang-up (`BYE`) never reached Asterisk: the Echo stayed in the call until the 60 s silence timeout ended it (0.1.1) |
| 14 | Same, phone on **mobile data** | **Pass.** The phone's hang-up arrived; the call ended at once |
| 15 | Packet capture on the test server, phone on Wi-Fi | The phone did not connect to the house directly; Linphone's server sent nothing to the house after the hang-up |
| 16 | House = baresip 4.14 with RFC 5626 outbound and a GRUU (libre patched to accept `sips:` routes), phone on Wi-Fi | Hang-up still never arrived: not a house-side addressing problem |
| 17 | Linphone's own log from the phone (same call) | **Cause found:** at hang-up Android switched the active network from Wi-Fi to the VPN app (`tun0`); Linphone set network reachability DOWN and discarded the BYE in state INIT, never sending it |

Lessons:
- **On Wi-Fi with a VPN app, Linphone for Android never sends its hang-up.** Its own log
  shows Android switching the active network from Wi-Fi to the VPN as the call ends;
  Linphone marks the network down and discards the pending BYE before sending it. Not
  fixable on the house side; the app ends the call after 3 s of silence instead.
- **Calls fail when the phone uses IPv6 and the house only has IPv4.** Linphone's server
  doesn't get the phone's in-call messages back to the house across that gap. The home
  network has no IPv6.
- **Never use port 5060 for the satellites.** The Echo's kernel SIP helper drops the
  plugin's call invites there. Use 5062 (or any other port).
- The HA action `esphome.<echo>_p3_sip_call` works from Developer Tools; it carries the
  call token the Echo requires.
