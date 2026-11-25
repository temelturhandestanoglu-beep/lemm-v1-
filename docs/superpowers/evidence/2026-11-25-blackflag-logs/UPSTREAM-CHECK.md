# Daniel upstream comparison, 2026-11-25

This is a bounded check for evidence relevant to the supplied Black Flag session,
not a survey of all graphics mods or a reason to replace the pinned host.

- The public releases API returned v0.9.0 dated 2026-11-18 as its newest listed
  release. A direct lookup for tag v0.10.0-pre.1 returned 404. The locally supplied
  pre.1 host remains identified by its actual file hash, not by that missing tag.
  Source: https://github.com/danielblnc/DLSS-NR-on-AMD/releases/tag/v0.9.0
- Black Flag reports #193 and #205 concern visual corruption beginning in the
  much older 0.3.1 series. A participant in #205 reports a later fix; that report
  does not establish a fix or cause for the present pre.1 integration.
  Sources: https://github.com/danielblnc/DLSS-NR-on-AMD/issues/193 and
  https://github.com/danielblnc/DLSS-NR-on-AMD/issues/205
- #206 describes a 0.4.1 overlay/staging recreation failure; #192 describes 0.3.0
  staging recreation with alternating input resources. These are useful historical
  failure classes, but their version, path and symptoms do not prove the present
  owned-list recording failure.
  Sources: https://github.com/danielblnc/DLSS-NR-on-AMD/issues/206 and
  https://github.com/danielblnc/DLSS-NR-on-AMD/issues/192

No production change or readiness bypass was based on these older reports. The
current repair evidence comes from the exact product source, the supplied logs,
the pinned host's disassembly and focused production-function regressions.
