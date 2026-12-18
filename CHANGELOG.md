# Changelog

## 1.0.0

Initial release of ASN Crafting Table.

- Encode, decode, validate and wrap UMTS RRC values for Releases '99, 11, 14 and 19. Release 19 UPER output can be compared with asn1c.
- Explore two independent workbench sessions for UMTS Releases '99, 11, 14 and 19, LTE Releases 11 and 18, NB-IoT Releases 13 and 18, and 5G NR Releases 15 and 18. Release 19 is the UMTS default and Release 18 is the default for LTE, NB-IoT and NR.
- Browse 5,947 radio examples under `examples/<release>/<standard>/`, including 760 for LTE, NB-IoT and NR. Release 11 separates UMTS and LTE into `examples/r11/umts/` and `examples/r11/lte/`.
- Edit and compare ASN.1 fields, inspect encoded bit ranges, and work with broadcast, control-channel and supported network signalling messages.
- Build portable Windows and Linux x64 CLI and workbench releases with `python build.py`.

The workbench listens on loopback by default. Network bindings are unauthenticated and should be used only on trusted networks.
