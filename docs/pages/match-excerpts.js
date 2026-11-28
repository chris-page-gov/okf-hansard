// Read the small, publication-bound excerpt list on the same host as this reader.
let pending;
export async function synergyExcerpts() {
  pending ??= load().catch((error) => { pending = undefined; throw error; });
  return pending;
}
async function load() {
  const directory = await fetch('hansard.json');
  if (!directory.ok) throw new Error('The collection directory could not be opened.');
  const bundle = (await directory.json()).bundles.find((b) => b.id === 'urn:okf:hansard');
  const ref = bundle?.voice_evidence?.['synergy-dwp']?.match_excerpts;
  if (!ref) return {snapshot: bundle?.snapshot, matches: []};
  const path = 'synergy-matches.json';
  if (!new URL(ref.url, location.href).pathname.endsWith('/' + path)) throw new Error('Unexpected match list.');
  const url = new URL(path, location.href);
  url.searchParams.set('sha256', ref.sha256);
  const response = await fetch(url);
  if (!response.ok) throw new Error('Match excerpts could not be opened.');
  const raw = await response.arrayBuffer();
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', raw));
  if (raw.byteLength !== ref.bytes || Array.from(hash, b => b.toString(16).padStart(2, '0')).join('') !== ref.sha256)
    throw new Error('The match excerpts have changed. Reload the collection.');
  const data = JSON.parse(new TextDecoder().decode(raw));
  if (data.snapshot !== bundle.snapshot || data.concept !== 'synergy-dwp') throw new Error('Unexpected match snapshot.');
  return data;
}

export function posting(row) {
  return [row.date, row.house, row.hansard, row.speaker, row.section, row.order, row.id];
}
