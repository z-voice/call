"""Asterisk's configuration, written from the app's settings.

Each rule here was proven in testing (docs/test-log.md):
- the house signs in to Linphone over TLS and encrypts audio with SRTP (SDES), accepting
  Linphone's AVPF offers; UDP or TCP lost the phone's answer;
- satellites sign in with one shared login on a port other than 5060;
- a satellite dials a family member by short name;
- a call to the house rings every satellite only if the caller's full address, domain
  included, is a family member's; anything else is refused;
- the hang-up handler stops, and never falls into the rules above.
"""

from __future__ import annotations

from pathlib import Path

from .options import LINPHONE_DOMAIN, FamilyMember, Options

# Call audio ports, shared by both legs of every call.
RTP_START: int = 10000
RTP_END: int = 10100

# How long a call rings before giving up, in seconds.
RING_SECONDS: int = 45

# How often the house renews its Linphone sign-in. Short, so a sign-in left over from a
# restart expires soon (Linphone offers incoming calls to every sign-in). Seconds.
REGISTRATION_SECONDS: int = 300

# A call whose far side has sent no audio for this long is hung up. Phones and satellites
# send audio every 20 ms during a call, even in silence, so a few seconds of nothing means
# the far side has gone. This also ends calls whose hang-up never arrives: Linphone for
# Android with a VPN app on Wi-Fi drops its hang-up when the call ends (docs/test-log.md).
# Seconds.
RTP_TIMEOUT: int = 3
RTP_TIMEOUT_HOLD: int = 300

# Asterisk modules this app never uses: they only fill the log with 'declined to load'.
UNUSED_MODULES: tuple[str, ...] = (
    "app_adsiprog.so", "app_agent_pool.so", "app_alarmreceiver.so", "app_amd.so", "app_confbridge.so",
    "app_festival.so", "app_followme.so", "app_getcpeid.so", "app_minivm.so", "app_page.so",
    "app_queue.so", "app_voicemail.so", "app_voicemail_imap.so", "cdr_csv.so", "cdr_manager.so",
    "cdr_sqlite3_custom.so", "cel_manager.so", "cel_sqlite3_custom.so", "chan_console.so", "chan_iax2.so",
    "chan_unistim.so", "pbx_ael.so", "pbx_dundi.so", "pbx_lua.so", "res_adsi.so", "res_ari.so",
    "res_ari_applications.so", "res_ari_asterisk.so", "res_ari_bridges.so", "res_ari_channels.so",
    "res_ari_device_states.so", "res_ari_endpoints.so", "res_ari_events.so", "res_ari_playbacks.so",
    "res_ari_recordings.so", "res_ari_sounds.so", "res_calendar.so", "res_hep.so", "res_hep_pjsip.so",
    "res_hep_rtcp.so", "res_http_media_cache.so", "res_parking.so", "res_phoneprov.so",
    "res_pjsip_notify.so", "res_pjsip_phoneprov_provider.so", "res_prometheus.so", "res_stun_monitor.so",
)

PRIVATE_NETWORKS: tuple[str, ...] = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def _escape(value: str) -> str:
    """Asterisk reads ';' as the start of a comment; '\\;' is a literal semicolon."""
    return value.replace(";", "\\;")


def pjsip_conf(options: Options, cert: Path, key: Path) -> str:
    house: str = options.house_account
    local_net: str = "\n".join(f"local_net={net}" for net in PRIVATE_NETWORKS)
    satellite_permit: str = ",".join(PRIVATE_NETWORKS)
    return f"""; Written by z-voice Call from the app's settings. Changes here are overwritten.

[global]
type=global
user_agent=z-voice-call
; the Debug setting: every SIP message in the log
debug={'yes' if options.debug else 'no'}

; --- the house line: Linphone over TLS, SRTP audio
[tls]
type=transport
protocol=tls
bind=0.0.0.0:5161
cert_file={cert}
priv_key_file={key}
ca_list_file=/etc/ssl/certs/ca-certificates.crt
verify_server=yes
method=tlsv1_2
{local_net}

[linphone-auth]
type=auth
auth_type=userpass
username={house}
password={_escape(options.house_password)}

[linphone-reg]
type=registration
transport=tls
outbound_auth=linphone-auth
server_uri=sip:{LINPHONE_DOMAIN}\\;transport=tls
client_uri=sip:{house}@{LINPHONE_DOMAIN}
contact_user={house}
expiration={REGISTRATION_SECONDS}
retry_interval=60
line=yes
endpoint=linphone

[linphone]
type=aor
contact=sip:{LINPHONE_DOMAIN}\\;transport=tls

[linphone]
type=endpoint
transport=tls
context=from-linphone
disallow=all
allow=ulaw,alaw
outbound_auth=linphone-auth
aors=linphone
from_user={house}
from_domain={LINPHONE_DOMAIN}
media_encryption=sdes
use_avpf=yes
rtp_symmetric=yes
force_rport=yes
rewrite_contact=yes
direct_media=no
ice_support=no
rtp_timeout={RTP_TIMEOUT}
rtp_timeout_hold={RTP_TIMEOUT_HOLD}

; --- satellites: one shared login, home network only, plain G.711 (the Echo plugin cannot encrypt)
; Never port 5060: the Echo kernel's SIP helper drops the plugin's call invites there.
[udp]
type=transport
protocol=udp
bind=0.0.0.0:{options.satellite_port}
{local_net}

[satellites]
type=auth
auth_type=userpass
username=satellites
password={_escape(options.satellite_password)}

[satellites]
type=aor
max_contacts=20
remove_existing=no
qualify_frequency=60

[satellites]
type=endpoint
transport=udp
context=from-satellites
disallow=all
allow=alaw,ulaw
auth=satellites
aors=satellites
; home network only: requests and registered contacts from anywhere else are refused
deny=0.0.0.0/0.0.0.0
permit={satellite_permit}
contact_deny=0.0.0.0/0.0.0.0
contact_permit={satellite_permit}
rtp_timeout={RTP_TIMEOUT}
rtp_timeout_hold={RTP_TIMEOUT_HOLD}
direct_media=no
rtp_symmetric=yes
force_rport=yes
rewrite_contact=yes
"""


def extensions_conf(options: Options) -> str:
    dial_lines: list[str] = []
    member: FamilyMember
    for member in options.family:
        dial_lines.append(f"exten => {member.dial_name},1,Dial(PJSIP/{member.linphone}@linphone,{RING_SECONDS})")
        dial_lines.append(" same => n,Hangup()")
    family_checks: list[str] = [
        f' same => n,GotoIf($["${{CALLER}}" = "{member.address}"]?family)' for member in options.family
    ]
    newline: str = "\n"
    return f"""; Written by z-voice Call from the app's settings. Changes here are overwritten.

[from-satellites]
; a satellite dials a family member by short name
{newline.join(dial_lines)}
; any other name is unknown
exten => _[0-9a-zA-Z+*#].,1,Hangup(1)
exten => h,1,Hangup()

[from-linphone]
; family only: the caller's full address (user AND {LINPHONE_DOMAIN}) must be a family
; member's; then every satellite rings. Anyone else is refused (403).
exten => {options.house_account},1,Set(FROM_HEADER=${{PJSIP_HEADER(read,From)}})
 same => n,Set(FROM_URI=${{CUT(FROM_HEADER,<,2)}})
 same => n,Set(FROM_URI=${{CUT(FROM_URI,>,1)}})
 same => n,Set(CALLER=${{TOLOWER(${{CUT(FROM_URI,\\;,1)}})}})
 same => n,NoOp(Incoming call from ${{CALLER}})
{newline.join(family_checks)}
 same => n,Hangup(21)
 same => n(family),Dial(PJSIP/satellites,{RING_SECONDS})
 same => n,Hangup()
; anything addressed to another name is refused
exten => _[0-9a-zA-Z+*#].,1,Hangup(21)
; the hang-up handler: stop here, never fall into the rules above
exten => h,1,Hangup()
"""


def rtp_conf() -> str:
    return f"[general]\nrtpstart={RTP_START}\nrtpend={RTP_END}\n"


def logger_conf() -> str:
    return "[logfiles]\nconsole => notice,warning,error,verbose\n"


def modules_conf() -> str:
    noload: str = "".join(f"noload => {module}\n" for module in UNUSED_MODULES)
    return f"[modules]\nautoload=yes\n{noload}"


def render(options: Options, cert: Path, key: Path) -> dict[str, str]:
    """All of Asterisk's configuration files, by file name."""
    return {
        "pjsip.conf": pjsip_conf(options, cert, key),
        "extensions.conf": extensions_conf(options),
        "rtp.conf": rtp_conf(),
        "logger.conf": logger_conf(),
        "modules.conf": modules_conf(),
    }
