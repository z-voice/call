# Changelog

## 0.1.3

- A call is hung up 3 seconds after the far side's audio stops (was 20). This ends calls straight away when a phone's hang-up is lost: Linphone for Android with a VPN app on Wi-Fi drops its hang-up as the call ends.

## 0.1.2

- A silent call is now hung up after 20 seconds instead of 60, so a satellite frees itself quickly when a hang-up is lost.
- The house renews its Linphone sign-in every 5 minutes, so sign-ins left over from a restart expire sooner.

## 0.1.1

- A call whose far side sends no audio for 60 seconds is hung up, so a lost hang-up cannot leave a satellite stuck in a call.
- New **Debug** setting: writes every call message to the log, for troubleshooting.
- Quieter log: Asterisk features the app never uses are no longer loaded.

## 0.1.0

- First version: satellites call family phones through Linphone; family members can call the house.
