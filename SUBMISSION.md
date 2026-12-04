# AcceptRelay

**Category** · Intelligent Contracts

AcceptRelay coordinates a shared image representation across clients with different HTTP preferences. It verifies every offered format against the IANA registry and ranks eligible representations by the least satisfied client, then by successive client quality scores. Other contracts can resolve an exact acceptance threshold against the published decision.

The leader and each validator fetch and parse the IANA registry independently. They recompute eligibility, each client's exact quality, the ranked vectors, and the chosen representation. Removing a registration can change the outcome with identical inputs. An explicit zero overrides wildcard preferences.

The source and replay cover exact threshold decisions, wildcard precedence, unregistered offers, different registry order, and registry disagreements. The contract uses integer quality values and stores the full decision evidence for downstream queries.
