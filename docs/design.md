# z-voice/call: design note (draft for approval)

Status: draft, updated 2026-12-19 after the first live tests (see [test-log.md](test-log.md)).
No project code yet.

## Goal

Say "call Dad" to a home voice satellite and Dad's Android phone rings. He answers
and we talk live, two-way, through the satellite. There are three fixed destinations:
kid, wife, Dad.

**Only family can call in** (changed 2026-12-19; was "outgoing only"). A call from a
family member's Linphone account rings **all** satellites at once; whoever is near one
answers it there. Calls from anyone else are refused.

## Decision

A **Linphone bridge through Asterisk**, with Asterisk running as a Home Assistant app:

```
Satellite (Echo + "Phone (SIP)" plugin)
   │  SIP/RTP, G.711, home network only (the plugin can't reach the internet)
   ▼
Asterisk (HA app: TECH7Fox/asterisk-hass-addons)
   │  SIP over TLS + SRTP audio, registered outward as the "house" Linphone account
   ▼
sip.linphone.org (free service: wakes the phone by push, relays the audio)
   ▼
Linphone app on each family phone (one free account each, default settings)
```

Why:
- No router or DNS changes, and the home IP isn't exposed: Asterisk only connects outward.
- Phones ring with the app closed (Linphone push).
- Calls are encrypted from the house to the phone, so family phones keep Linphone's
  default "encryption mandatory" setting.
- Light: idle Asterisk measured at 14 MB of memory and 0.3% of one CPU core.
- No custom code in the call path, only configuration.

Why not VoIP Stack (the earlier plan): it can't encrypt calls (SRTP is listed as
unsupported), and Linphone accounts refuse unencrypted calls by default.

## Accounts (the minimum)

| Where | Accounts | Notes |
|---|---|---|
| Asterisk | 1 login, shared by every satellite | Future satellites reuse it |
| Linphone | 1 house account (`smithhouse`) | Asterisk signs in as this one |
| Linphone | 1 each for kid, wife, Dad | Needed for push ringing; default app settings |

## Who it's for and how it installs

For my family first, but packaged so other households can install it with little
effort ("share the love"). The target install for a new household:

1. Add the **z-voice Call** HA app (our own Alpine + Asterisk + Python image, ~180 MB
   on disk, Asterisk ~14 MB memory idle) and fill in one settings form: the house Linphone login, the
   family list (name → Linphone address) and a satellite password. The app writes the
   Asterisk config; nobody edits config files.
2. Set up the Phone (SIP) plugin on one Echo, then use the Echo's built-in "Copy
   plugins" for the rest. The button press on install is a hassmic security rule and
   stays.
3. Each family member installs Linphone, signs in with their own free account, and
   switches off **Settings → Network → IPv6** (needed while the house has no IPv6).
   Account creation stays manual (Linphone's terms forbid automated sign-ups).

The "call {person}" voice command ships with it (a small integration or blueprint),
with nothing to configure beyond the family list.

## What z-voice/call will contain

Configuration and docs, no integration code to start with:

1. **Asterisk config** for the HA app's custom-config folder
   (`/addon_configs/b35499aa_asterisk/asterisk/custom`). It's based on the tested config:
   - a TLS transport and the Linphone registration (`line=yes`);
   - a Linphone endpoint with `media_encryption=sdes`, G.711 only, `rtp_symmetric`,
     `force_rport`, `rewrite_contact`;
   - one satellite login (G.711, home network);
   - the dialplan: the family list (`dad`, `wife`, `kid` → their Linphone usernames),
     used both ways. Outgoing: a short name dials that person. Incoming: a caller on the
     list rings all satellites (`Dial(PJSIP/satellites)` rings every Echo signed in to the
     shared login); **anyone else is hung up on** (`403`).
2. **HA package (YAML)**: the voice sentences "call {person}" and "hang up". It finds
   which satellite heard the command and runs that Echo's `esphome.<echo>_p3_sip_call`
   with the person's short name.
3. **Setup guide**: install the app, drop in the config, fill in the passwords, set up
   each Echo's plugin, and install Linphone on each phone.

Other satellite types join later as SIP devices on the same Asterisk login. The
Linphone side doesn't change.

## Rules learned from testing

- **The link to Linphone must use TLS.** Over UDP and TCP, the phone's "answered"
  message never arrived. Over TLS it did, every time.
- **Satellites must not use port 5060.** The Echo's kernel has a built-in SIP helper
  (`nf_conntrack_sip`) that drops the plugin's call invites on 5060. The satellite login
  uses **5062**.
- The Echo and Linphone both use G.711, so Asterisk only re-encrypts the audio and never
  converts it.
- Linphone's server relays the audio (`176.31.149.179`), so no ICE, STUN or TURN
  is needed on the house side.

## Safety and privacy

- **Family only, inbound**: the dialplan lets a call in only if the caller's Linphone
  address is on the family list; everything else is refused. The Echo plugin only
  accepts rings from Asterisk's address, and the Echo can only talk to that one address.
- **Only a person at the Echo answers.** hassmic never lets an incoming call be answered
  by HA, an automation or the plugin, so nobody can listen in remotely. Do-not-disturb
  and microphones-off refuse calls, and after 3 unanswered rings in 10 minutes the Echo
  stops ringing for the rest of that time.
- **Caller-ID trust (tested 2026-12-19):** a call claiming `dad.smith@sip.linphone.org`
  without the password gets `407` from Linphone's server and never reaches the house.
  But a call claiming `dad.smith@example.com` **is** passed on. So the inbound check
  must match the **full address** (user and `sip.linphone.org` domain, read from the
  `From` header), never the username alone.
- The satellite login uses a long random password and stays on the home network.
- Between Asterisk and the phones, both call setup (TLS) and audio (SRTP) are
  encrypted. The audio keys travel through Linphone's server inside the encrypted
  setup messages, so in principle Linphone's operator could decrypt calls. That's
  accepted for family calls.
- Between the Echo and Asterisk, audio is unencrypted on the home network, because
  the plugin can't encrypt.
- Each family member has their own Linphone account, as Linphone's terms require.

## Risks

| Risk | What we do |
|---|---|
| The HA app has one maintainer | It's only packaging. The same config runs in plain Docker (tested on a test server) or on TrueNAS |
| The Echo plugin system is experimental, and the plugin has one author | Pin versions; the design stays satellite-agnostic |
| Linphone's free service has no guarantee | Accept it. Fallback: a paid SIP provider that offers TLS/SRTP, with the same Asterisk setup |
| Push is unreliable if the app is force-stopped or battery-optimised | Setup guide covers Android battery settings |
| HA app quirks (default extensions, certificates) | Check during the home test; switch off "auto add extensions" |

## Proven so far (2026-12-19)

The full outside path works end to end: Asterisk on the test server → TLS/SRTP → Linphone →
push → my phone (filtering VPN app on, mobile data). I heard the house's beeps and the
house recorded my voice.

The home side works too: an Echo signed in to Asterisk (port 5062), an HA action made
it call my phone, and we talked both ways through the Echo. Calls to the house are
refused (`403`) and the Echo stays silent. Details are in [test-log.md](test-log.md).

A dropout on calls from phones on mobile data turned out to be IPv6: the phone used
IPv6, the house has only IPv4, and Linphone's server didn't get the phone's in-call
messages back across that gap. With **IPv6 switched off in the Linphone app**, calls in
both directions held steadily past 1½ minutes on mobile data. Everything in the design
is now proven.

The app is installed in HA and working (0.1.3). One known limit: Linphone for Android
with a VPN app on Wi-Fi discards its hang-up as the call ends (Android switches the active
network at that moment); the app ends such calls after 3 s of silence. Reported to Linphone.
Still to do: the voice command.

## Next test: at home with the real pieces

1. Install the Asterisk HA app and add the config (house login, family list with only
   `dad` → `dad.smith` for now).
2. Turn on Plugins and Community plugins on one Echo, install **Phone (SIP)**, and point
   it at HA's IP. Pass: HA shows "Phone line" = `registered`.
3. From Developer Tools, run `esphome.<echo>_p3_sip_call` with `number: dad`. Pass: my
   phone rings and we talk both ways through the Echo.
4. Call `smithhouse` from Linphone. Pass: Asterisk hangs up and the Echo stays silent.
5. Add the voice sentence and say "call me" to the Echo. Pass: same as step 3.

## Open questions (one at a time, after approval)

1. The exact voice wording and names ("Dad", "Grandpa", ...).
2. What the satellite says when a call isn't answered or fails.
3. Whether the house Linphone account stays `smithhouse` or gets a clearer name.
