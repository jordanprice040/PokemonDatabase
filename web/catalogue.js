// The published catalogue comes as one file per source, so a source can be credited, licensed or left out by itself.
// merge() puts the files back together in the shape Core.unpack reads. item() opens one entry's facts from its facts file.
const Catalogue = (() => {
  // Given an earlier result as `into`, it adds the new files after what is already there.
  function merge(parts, names, into) {
    const out = into?.catalog || { sets: [], items: [], kinds: names.kinds, lines: [], languages: [null], details: [{}], names: names.names, names_ja: names.names_ja, private: [] }, where = into?.where || new Map, bySet = new Map(out.sets.map((s, i) => [s.name, i])), byDetail = new Map(out.details.map((d, i) => [JSON.stringify(d), i]))
    const at = (list, v) => { const i = list.indexOf(v); return i < 0 ? list.push(v) - 1 : i }
    for (const p of parts) {
      const set = p.sets.map(s => { if (bySet.has(s.name)) { const i = bySet.get(s.name); out.sets[i].count += s.count; return i } bySet.set(s.name, out.sets.length); return out.sets.push({ ...s }) - 1 })
      const line = p.lines.map(v => at(out.lines, v)), lang = p.languages.map(v => at(out.languages, v)), more = p.details.map(d => { const k = JSON.stringify(d); if (!byDetail.has(k)) byDetail.set(k, out.details.push(d) - 1); return byDetail.get(k) })
      p.items.forEach(([id, title, s, pic, dex, kind, l, year, number, g, rests, d], i) => { out.items.push([id, title, set[s], pic, dex, kind, line[l], year, number, lang[g], rests, more[d]]); where.set(id, `${p.key}-${Math.floor(i / p.chunk)}`) })
    }
    return { catalog: out, where }
  }
  const STATUS = ['documented', 'reported', 'hand_checked']
  function item(file, id) {
    const r = file.items[id]; if (!r) return null
    return { notes: file.notes[r[0]], facts: Object.fromEntries(r[1].map(([field, value, status, url, also = []]) => [file.fields[field], { value, status: STATUS[status], source: file.urls[url], also: also.map(u => file.urls[u]) }])) }
  }
  return { merge, item }
})()
if (typeof module !== 'undefined') module.exports = Catalogue
