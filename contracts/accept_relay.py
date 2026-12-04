# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import csv
import hashlib
import io
import json
import re

from genlayer import *


SOURCE = "https://www.iana.org/assignments/media-types/image.csv"
TOKEN = r"[a-z0-9][a-z0-9!#$&^_.+\-]{0,63}"
RANGE = rf"(?:{TOKEN}/(?:{TOKEN}|\*)|\*/\*)"
QUALITY = r"(?:0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)"


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _parse_accept(header: str) -> dict:
    if len(header) > 1_024 or re.fullmatch(r"[\x20-\x7e\t]*", header) is None:
        raise gl.vm.UserError("Invalid Accept field")
    if not header.strip():
        return {"*/*": 1_000}
    entries = header.lower().split(",")
    if len(entries) > 24:
        raise gl.vm.UserError("Too many media ranges")
    weights = {}
    for entry in entries:
        match = re.fullmatch(rf"({RANGE})(?:[ \t]*;[ \t]*q[ \t]*=[ \t]*({QUALITY}))?", entry.strip())
        if match is None or match[1] in weights:
            raise gl.vm.UserError("Invalid or duplicate Accept media range")
        value = match[2] or "1"
        whole, _, fraction = value.partition(".")
        weights[match[1]] = int(whole) * 1_000 + int(fraction.ljust(3, "0"))
    return weights


def _registry() -> dict:
    response = gl.nondet.web.get(SOURCE)
    if response.status != 200 or len(response.body) > 80_000:
        raise gl.vm.UserError("IANA image registry unavailable")
    try:
        reader = csv.DictReader(io.StringIO(response.body.decode("utf-8-sig")), strict=True)
        if reader.fieldnames != ["Name", "Template", "Reference"]:
            raise ValueError("Unexpected registry column layout")
        rows = list(reader)
        if not 3 <= len(rows) <= 512:
            raise ValueError("Unexpected registry row count")
        registry = {}
        for row in rows:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Irregular registry row")
            label = row["Name"].strip().lower()
            if re.fullmatch(TOKEN, label) is None:
                continue
            media_type = "image/" + label
            template = row["Template"].strip().lower()
            if template and template != media_type:
                continue
            if media_type in registry:
                raise ValueError("Duplicate media type in registry")
            reference = " ".join(row["Reference"].split())
            if len(reference) > 512:
                raise ValueError("Oversized registry reference")
            registry[media_type] = {"template": template, "reference": reference}
        if not {"image/png", "image/jpeg", "image/gif"} <= set(registry):
            raise ValueError("Missing standard image entries")
        return registry
    except (UnicodeError, TypeError, ValueError, csv.Error):
        raise gl.vm.UserError("Invalid IANA image registry evidence")


def _decide(offered: list[str], groups: list[dict], registry: dict) -> dict:
    candidates = []
    selection = None
    best_vector = []
    for media_type in offered:
        registration = registry.get(media_type)
        client_quality = [client.get(media_type, client.get("image/*", client.get("*/*", 0))) for client in groups]
        leximin = sorted(client_quality)
        candidates.append({"media_type": media_type, "registration": registration,
                           "client_quality": client_quality, "leximin": leximin})
        if registration is not None and leximin[0] > 0 and leximin > best_vector:
            selection, best_vector = media_type, leximin
    return {"source": SOURCE, "preferences": groups, "candidates": candidates, "best": selection,
            "maximum_common_floor": best_vector[0] if best_vector else 0}


class AcceptRelay(gl.Contract):
    negotiations: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def negotiate(self, offered: list[str], accept: list[str]) -> dict:
        if not 1 <= len(offered) <= 8 or not 1 <= len(accept) <= 8:
            raise gl.vm.UserError("Expected one to eight offered formats and clients")
        normalized = sorted(value.lower().strip(" \t") for value in offered)
        if any(re.fullmatch(r"image/" + TOKEN, value) is None for value in normalized) or len(set(normalized)) != len(normalized):
            raise gl.vm.UserError("Expected distinct, parameter-free image format names")
        clients = [_parse_accept(header) for header in accept]

        def observe():
            return _canonical(_decide(normalized, clients, _registry()))

        def validate(leader):
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return observe() == leader.calldata
            except gl.vm.UserError:
                return False

        agreed = gl.vm.run_nondet_unsafe(observe, validate)
        key = hashlib.sha256(agreed.encode("utf-8")).hexdigest()
        result = json.loads(agreed)
        result["id"] = key
        self.negotiations[key] = _canonical(result)
        return result

    @gl.public.view
    def get_negotiation(self, key: str) -> dict | None:
        return json.loads(self.negotiations[key]) if len(key) == 64 and key in self.negotiations else None

    @gl.public.view
    def resolve(self, key: str, minimum_quality: u32) -> dict | None:
        result = self.get_negotiation(key)
        if result is None or not 1 <= minimum_quality <= 1_000:
            return None
        quality = result["maximum_common_floor"]
        return {"required_quality": minimum_quality, "maximum_common_floor": quality,
                "representation": result["best"] if quality >= minimum_quality else None}
