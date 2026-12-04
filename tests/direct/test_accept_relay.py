import re

import pytest


SOURCE = "https://www.iana.org/assignments/media-types/image.csv"
RECORDS = ("Name,Template,Reference\r\n"
           "png,image/png,[PNG]\r\njpeg,image/jpeg,[RFC 2046]\r\ngif,image/gif,[GIF]\r\n"
           "webp,image/webp,[RFC 9649]\r\navif,image/avif,[AVIF]\r\n")
OFFERS = ["image/webp", "image/png", "image/avif", "image/x-genlayer-unregistered"]
GROUP = [
    "image/png;q=0.7,image/webp;q=0.7,image/avif;q=0.3,image/x-genlayer-unregistered",
    "image/png;q=0.8,image/webp;q=0.7,image/avif;q=0.9,image/x-genlayer-unregistered",
    "image/png;q=0.8,image/webp,image/avif;q=0.7,image/x-genlayer-unregistered",
]


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/accept_relay.py", sdk_version="v0.2.16")


def provide(vm, body=RECORDS, status=200):
    vm.clear_mocks()
    vm.mock_web(re.escape(SOURCE), {"status": status, "body": body.encode()})


def test_leximin_uses_second_lowest_and_binds_exact_threshold(direct_vm, contract, direct_bob):
    provide(direct_vm)
    with direct_vm.prank(direct_bob):
        result = contract.negotiate(OFFERS, GROUP)
    assert direct_vm.run_validator() is True
    assert result["best"] == "image/png" and result["maximum_common_floor"] == 700
    by_type = {item["media_type"]: item for item in result["candidates"]}
    assert by_type["image/png"]["leximin"] == [700, 800, 800]
    assert by_type["image/webp"]["leximin"] == [700, 700, 1000]
    assert by_type["image/x-genlayer-unregistered"]["client_quality"] == [1000, 1000, 1000]
    assert by_type["image/x-genlayer-unregistered"]["registration"] is None
    key = result["id"]
    assert contract.get_negotiation(key) == result
    assert contract.resolve(key, 700) == {"required_quality": 700, "maximum_common_floor": 700, "representation": "image/png"}
    assert contract.resolve(key, 701) == {"required_quality": 701, "maximum_common_floor": 700, "representation": None}


def test_explicit_zero_overrides_wildcard_and_empty_field_is_absence(direct_vm, contract):
    provide(direct_vm)
    result = contract.negotiate(["image/png", "image/webp"], ["image/png;q=0,image/*;q=0.45,*/*", ""])
    assert result["best"] == "image/webp"
    assert result["candidates"][0]["client_quality"] == [0, 1000]
    assert result["candidates"][1]["client_quality"] == [450, 1000]
    vetoed = contract.negotiate(["image/png"], ["image/png;q=0,*/*"])
    assert vetoed["best"] is None and vetoed["maximum_common_floor"] == 0
    assert contract.resolve(vetoed["id"], 1)["representation"] is None
    assert contract.resolve(vetoed["id"], 0) is None


def test_registry_membership_changes_the_winner(direct_vm, contract):
    choices, headers = ["image/avif", "image/png"], ["image/avif,image/png;q=0.6"]
    provide(direct_vm)
    first = contract.negotiate(choices, headers)
    provide(direct_vm, RECORDS.replace("avif,image/avif,[AVIF]\r\n", ""))
    assert direct_vm.run_validator() is False
    second = contract.negotiate(choices, headers)
    assert (first["best"], second["best"]) == ("image/avif", "image/png")
    assert contract.resolve(first["id"], 1000)["representation"] == "image/avif"


def test_input_and_registry_order_normalize_to_the_same_result(direct_vm, contract):
    provide(direct_vm)
    first = contract.negotiate(["IMAGE/WEBP", "image/png"], ["Image/* ; Q = 1.000 , text/html;q=0.200"])
    rows = RECORDS.splitlines()
    provide(direct_vm, "\n".join([rows[0], *reversed(rows[1:])]))
    assert direct_vm.run_validator() is True
    second = contract.negotiate(["image/png", "image/webp"], ["text/html;q=0.2,image/*"])
    assert first == second and first["best"] == "image/png"


@pytest.mark.parametrize("field", ["image/png;q=0.0001", "image/png;q=1.001", "image/png,image/png;q=0.1",
                                   "image/webp;v=1", "*/png", "image/png\r\nimage/webp"])
def test_ambiguous_or_invalid_client_quality_fails_closed(direct_vm, contract, field):
    with direct_vm.expect_revert("Invalid"):
        contract.negotiate(["image/png"], [field])


def test_invalid_registry_fails_closed(direct_vm, contract):
    provide(direct_vm, RECORDS + "png,image/png,[Different]\r\n")
    with direct_vm.expect_revert("Invalid IANA image registry evidence"):
        contract.negotiate(["image/png"], ["image/*"])
