# Changelog

## 0.1.1

- A call whose far side sends no audio for 60 seconds is hung up, so a lost hang-up cannot leave a satellite stuck in a call.
- New **Debug** setting: writes every call message to the log, for troubleshooting.
- Quieter log: Asterisk features the app never uses are no longer loaded.

## 0.1.0

- First version: satellites call family phones through Linphone; family members can call the house.
