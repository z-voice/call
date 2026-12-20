# z-voice Call

Say "call Dad" to a voice satellite and Dad's phone rings; he answers and you talk through the satellite.
Family members can also call the house: every satellite rings, and whoever is near one answers it there.
Calls from anyone else are refused.

How it works: the satellites sign in to this app (a small Asterisk phone system) on your home network.
The app signs in to the free Linphone service as your "house" account, and calls go to and from
the Linphone app on each family member's phone. Calls are encrypted between the house and the phones.
Nothing needs opening on your router.

## 1. Linphone accounts

Create free accounts at <https://subscribe.linphone.org/register/email>:

- one for the **house** (for example `smithhouse`);
- one for **each family member** (or they make their own).

## 2. This app's settings

| Setting | What to enter |
|---|---|
| House Linphone account | The house account's user name |
| House Linphone password | Its password |
| Satellite password | Make up a long password (12+ characters). You enter it on each satellite |
| Satellite port | Keep `5062`. Never `5060`: Echo satellites drop calls on that port |
| Family | For each person: **Name** (what you say: "call Dad") and **Linphone** (their account name) |

Start the app. Its log should end with `house line …, satellites on UDP 5062, family: …`.

## 3. Each family member's phone (Android)

1. Install **Linphone** and sign in with their Linphone account.
2. Allow notifications and the microphone.
3. In Linphone, open **Settings → Network** and switch **IPv6 off**. (On mobile data, calls drop
   after a few seconds when the phone uses IPv6 and your home has only IPv4.)
4. Exclude Linphone from battery optimisation, so it can ring when it is closed.

## 4. Each satellite

### Echo (echo-dot-assist)

On the Echo's settings page:

1. **Plugins**: switch on **Plugins** and **Community plugins**.
2. **Browse plugins**: install **Phone (SIP)** and press the Echo's action button to accept.
3. In the plugin's settings enter:
   - **Phone system**: your Home Assistant's IP address;
   - **Port**: `5062`;
   - **Extension**: `satellites`;
   - **Password**: the satellite password from step 2.

For more Echos, use **Copy plugins** on the Plugins page instead of typing the settings again.

To answer a call, press the action button. Answering by voice ("<wake word>, answer") is off by
default: **Voice → Calls → Answer calls by voice**.

## Calling from Home Assistant

Each Echo has an action `esphome.<echo>_p3_sip_call` with `number:` set to a family member's name
in lower case without spaces (for "Grandpa Joe": `grandpajoe`).

## Limits

- One call at a time per satellite. Do-not-disturb or microphones off refuse calls.
- After three unanswered rings within ten minutes, an Echo stops ringing for the rest of that time.
- A phone on your **home Wi-Fi**: when it hangs up, Linphone's server does not pass the hang-up on
  to the house. The satellite notices the silence and ends the call about 20 seconds later.
  Phones on mobile data or other networks hang up normally.
- Audio between satellites and the app is not encrypted (it stays on your home network).
- Linphone's free service comes with no guarantee.
