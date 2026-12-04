import assert from "node:assert/strict";
import { createHash } from "node:crypto";

export const source = "https://www.iana.org/assignments/media-types/image.csv";
export const offers = ["image/webp", "image/png", "image/avif", "image/x-genlayer-unregistered"];
export const accept = [
  "image/png;q=0.7,image/webp;q=0.7,image/avif;q=0.3,image/x-genlayer-unregistered",
  "image/png;q=0.8,image/webp;q=0.7,image/avif;q=0.9,image/x-genlayer-unregistered",
  "image/png;q=0.8,image/webp,image/avif;q=0.7,image/x-genlayer-unregistered",
];

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

export function sha(value) {
  return createHash("sha256").update(value).digest("hex");
}

function records(csv) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  const text = csv.replace(/^\uFEFF/, "").replace(/\r\n/g, "\n").trimEnd() + "\n";
  for (let cursor = 0; cursor < text.length; cursor++) {
    const char = text[cursor];
    if (char === '"') {
      if (quoted && text[cursor + 1] === '"') {
        cell += char;
        cursor++;
      } else quoted = !quoted;
    } else if (!quoted && (char === "," || char === "\n")) {
      row.push(cell);
      cell = "";
      if (char === "\n") {
        if (row.length !== 1 || row[0] !== "") rows.push(row);
        row = [];
      }
    } else cell += char;
  }
  assert(!quoted && !row.length);
  return rows;
}

function qualityMap(header) {
  if (!header.trim()) return { "*/*": 1000 };
  return Object.fromEntries(header.toLowerCase().split(",").map(range => {
    const [type, parameter] = range.split(";").map(value => value.trim());
    if (parameter === undefined) return [type, 1000];
    const match = /^q\s*=\s*([01])(?:\.(\d{0,3}))?$/.exec(parameter);
    assert(match);
    const quality = Number(match[1]) * 1000 + Number((match[2] ?? "").padEnd(3, "0"));
    assert(quality <= 1000);
    return [type, quality];
  }));
}

function compareScores(left, right) {
  for (const [index, quality] of left.entries()) {
    if (quality !== right[index]) return right[index] - quality;
  }
  return 0;
}

export function compileNegotiation(csv) {
  const [header, ...rows] = records(csv);
  assert.deepEqual(header, ["Name", "Template", "Reference"]);
  assert(rows.length >= 3 && rows.length <= 512);
  const registry = new Map();
  for (const row of rows) {
    assert.equal(row.length, 3);
    const [name, template, reference] = row.map(value => value.trim());
    if (!/^[a-z0-9][a-z0-9!#$&^_.+-]{0,63}$/i.test(name)) continue;
    const type = `image/${name.toLowerCase()}`;
    if (template && template.toLowerCase() !== type) continue;
    assert(!registry.has(type));
    registry.set(type, { template: template.toLowerCase(), reference: reference.replace(/\s+/g, " ") });
  }
  for (const type of ["image/png", "image/jpeg", "image/gif"]) assert(registry.has(type));
  const preferences = accept.map(qualityMap);
  const candidates = [...offers].sort().map(media_type => {
    const client_quality = preferences.map(values => {
      // Consider the entire client's preference map and rank the applicable ranges by specificity.
      const applicable = Object.entries(values).filter(([range]) => [media_type, "image/*", "*/*"].includes(range));
      const specificity = range => Number(range !== "*/*") + Number(!range.endsWith("/*"));
      applicable.sort(([left], [right]) => specificity(right) - specificity(left));
      return applicable[0]?.[1] ?? 0;
    });
    return { media_type, registration: registry.get(media_type) ?? null, client_quality, leximin: [...client_quality].sort((a, b) => a - b) };
  });
  const winner = candidates.filter(row => row.registration !== null && row.leximin[0] > 0)
    .sort((left, right) => compareScores(left.leximin, right.leximin))[0];
  const profile = canonical({ source, preferences, candidates, best: winner?.media_type ?? null, maximum_common_floor: winner?.leximin[0] ?? 0 });
  return canonical({ ...profile, id: sha(JSON.stringify(profile)) });
}

export async function independentlyNegotiate() {
  const response = await fetch(source, { signal: AbortSignal.timeout(20_000) });
  assert(response.ok, `IANA registry HTTP ${response.status}`);
  return compileNegotiation(await response.text());
}
