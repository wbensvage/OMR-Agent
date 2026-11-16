# Vendored / external code

| Path | What | Version | Source | License |
|---|---|---|---|---|
| abc2xml/v238/abc2xml.py | W. Vree abc2xml | 238 | abctoolkit 0.0.6 (`Audio2PianoScore/abctoolkit-0.0.6/src/abctoolkit/abc2xml.py`) — same version our export/eval path used | LGPL |
| abc2xml/v245/abc2xml.py | W. Vree abc2xml | 245 | NotaGen repo `data/abc2xml.py` (= Legato's `utils/abc2xml.py` version) | LGPL |
| ext/ (not committed) | external OMR systems (copista, homr, ...) | pinned commit per repo, recorded below when added | — | per repo |

abcm2ps: EasyABC bundle 8.14.12, path set in `configs/paths.yaml`.

## C validation, 2026-11-13

- xml2abc/xml2abc.py: v174 + pdf2abc patches, copied unchanged from
  `../Ma/pdf2abc/tools/xml2abc_updated/xml2abc.py`; LGPL notice retained.
  This is an instrumentation converter, not the completed D2 canonicaliser.
- ext/copisteria: c685f280914d91a694494588d9f6a376d7917eba, Apache-2.0.
  Original checkout unchanged. Worker uses fp16 instead of unsupported bf16 autocast on RTX 2080.
- ext/homr: f6d0111bbe2c8a7b4868578607d0444bf71b4146, AGPL-3.0; checkout only so far.
- copista model revisions and verified SHA256: `weights/copista/SHA256.json`.
