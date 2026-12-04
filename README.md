# AcceptRelay

**Choose one registered image format for a group of HTTP clients.**

[![GenVM checks](https://github.com/mahdidaawsh-commits/accept-relay/actions/workflows/checks.yml/badge.svg)](https://github.com/mahdidaawsh-commits/accept-relay/actions/workflows/checks.yml)
[Contract](contracts/accept_relay.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

AcceptRelay calculates a shared representation for up to eight clients with different image preferences. It checks offered formats against the live IANA image registry and publishes the exact quality vector for every offer. A downstream contract can require any minimum quality and reuse the recorded result.

```mermaid
flowchart LR
    A[Offers and client Accept fields] --> L[Leader evaluates registered choices]
    A --> V[Validators independently evaluate choices]
    I[IANA image registry] --> L
    I --> V
    L --> C{Registration and exact score agreement}
    V --> C
    C --> R[Store result and quality vectors]
    R --> Q[Resolve a minimum-quality request]
```

## Preferences and consensus

Each node independently retrieves the IANA CSV, checks its columns and registry rows, then looks up every offer. Each validator independently scores the whole group against that evidence. Equivalence covers registration references, client qualities, the winner, and the maximum supported floor. [IANA registry](https://www.iana.org/assignments/media-types/media-types.xhtml#image) · [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

Each client contributes one `Accept` field. The supported syntax uses parameter-free media ranges and an optional `q` value with up to three decimal places. An empty input represents absence of the field. For an image offer, an exact range overrides `image/*`, which overrides `*/*`. An unmatched offer receives zero. This preserves an explicit `q=0` under a broad wildcard. [HTTP Semantics, Accept](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1)

Only registered offers with positive quality for every client can win. The contract sorts each eligible offer's client scores from lowest to highest and compares those vectors lexicographically, starting with the least satisfied client. This is the leximin rule. Equal vectors resolve by media type name. Quality is measured in integer thousandths throughout.

| Method | Result |
| --- | --- |
| `negotiate(offered, accept)` | Fetch the registry and publish the shared choice plus its evidence and exact scores. |
| `get_negotiation(id)` | Read the immutable negotiation record. |
| `resolve(id, minimum_quality)` | Return the selected representation if every client meets the threshold, or an empty choice. |

The result describes the supplied preferences and registrations observed at negotiation time. Consumers provide offers and client preferences from their own application context.

## StudioNet demonstration

[Contract on StudioNet](https://explorer-studio.genlayer.com/address/0x1Cd205a28153aff123864EB8b5e052E840Ad45a3) · [Proof JSON](proofs/studionet.json) · [Deployment run](https://github.com/mahdidaawsh-commits/accept-relay/actions/runs/47298712926)

Three clients negotiate across four offers. The sorted quality vectors use integer thousandths.

| Offer | IANA registration | Sorted quality vector |
| --- | --- | --- |
| `image/avif` | Registered | `[300, 700, 900]` |
| `image/png` | Registered | `[700, 800, 800]` |
| `image/webp` | Registered | `[700, 700, 1000]` |
| `image/x-genlayer-unregistered` | Absent | `[1000, 1000, 1000]` |

PNG and WebP both satisfy a floor of `700`. PNG wins on the next score. The unregistered offer is excluded. At `701`, `resolve` returns an empty choice.

| Finalized transaction | Agree votes |
| --- | --- |
| [Deployment](https://explorer-studio.genlayer.com/tx/0x2290baea79a2e0dcfb2101be500a2468718c7ebf5f3a79fcc0c298d32a55bd3b) | 3 of 5 |
| [IANA negotiation](https://explorer-studio.genlayer.com/tx/0xa3874fe0e9a8f1e5d33618f38d97e86f2c38063fc3b7b80709a659036b332074) | 4 of 5 |

## Checks

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/accept_relay.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```

`npm run verify` checks the deployed source and finalized receipts, independently recomputes the decision against the current IANA registry, and reads both thresholds from the contract.
