# AcceptRelay

**Category** · Intelligent Contracts

AcceptRelay coordinates a shared image representation across clients with different HTTP preferences. It verifies every offered format against the IANA registry and ranks eligible representations by the least satisfied client, then by successive client quality scores. Other contracts can resolve an exact acceptance threshold against the published decision.

The leader and each validator fetch and parse the IANA registry independently. They recompute eligibility, each client's exact quality, the ranked vectors, and the chosen representation. Removing a registration can change the outcome with identical inputs. An explicit zero overrides wildcard preferences.

In the finalized StudioNet demonstration, four of five votes agreed on the negotiation. All three clients gave the unregistered offer their highest score. The registry check excluded it. PNG won among the registered offers, and contract readback returned PNG at `0.700` and an empty choice at `0.701`. [StudioNet contract](https://explorer-studio.genlayer.com/address/0x1Cd205a28153aff123864EB8b5e052E840Ad45a3) · [Negotiation transaction](https://explorer-studio.genlayer.com/tx/0xa3874fe0e9a8f1e5d33618f38d97e86f2c38063fc3b7b80709a659036b332074) · [Proof with receipts and readback](proofs/studionet.json)

Eleven tests cover exact threshold decisions, wildcard precedence, unregistered offers, different registry order, and registry disagreements. The contract uses integer quality values and stores the full decision evidence for downstream queries. [Contract source](contracts/accept_relay.py) · [GenVM lint and tests](https://github.com/mahdidaawsh-commits/accept-relay/actions/runs/47298313414)
