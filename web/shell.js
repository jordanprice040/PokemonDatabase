// The menu and its icons, shared by the app and the website. The page writes <nav> with its main buttons, then <div class="extra"> with the rest.
// It loads right after the menu, before the rest of the page. Until the page sets Shell.listening, a tap on the menu is kept in the address, and the page opens it once it is ready.
// On a phone the main buttons sit along the bottom. The rest are always behind "More".
const Shell = (() => {
  const D = {
    search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>', mine: '<rect x="3.5" y="7" width="11.5" height="14" rx="1.6"/><path d="m8.5 3.6 9.6 1.9a1.6 1.6 0 0 1 1.3 1.9l-1.9 9.4"/>', wish: '<path d="M12 20.5S3.5 15.6 3.5 9.3A4.6 4.6 0 0 1 12 6.8a4.6 4.6 0 0 1 8.5 2.5c0 6.3-8.5 11.2-8.5 11.2z"/>',
    binders: '<path d="M5.5 3.5h13a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1v-15a1 1 0 0 1 1-1zM8.5 3.5v17M12 8h4.5M12 12h4.5"/>', find: '<path d="M4 8.5V5a1 1 0 0 1 1-1h3.5M15.5 4H19a1 1 0 0 1 1 1v3.5M20 15.5V19a1 1 0 0 1-1 1h-3.5M8.5 20H5a1 1 0 0 1-1-1v-3.5"/><circle cx="12" cy="12" r="3.2"/>',
    scan: '<path d="M4.5 7.5h3L9 5h6l1.5 2.5h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1v-10a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.6"/>',
    more: '<path d="M4 6.5h16M4 12h16M4 17.5h16"/>', plus: '<path d="M12 5v14M5 12h14"/>', check: '<path d="m4.5 12.5 5 5 10-11"/>'
  }
  const icon = k => D[k] ? `<svg class="ic ic-${k}" viewBox="0 0 24 24" aria-hidden="true">${D[k]}</svg>` : ''
  const mark = '<svg class="mark" viewBox="0 0 30 30" aria-hidden="true">' + Array.from({ length: 9 }, (_, i) => { const x = 1 + i % 3 * 10, y = 1 + (i / 3 | 0) * 10; return i === 5 ? `<rect class="odd" x="${x}" y="${y}" width="8" height="8" rx="1.6" transform="rotate(18 ${x + 4} ${y + 4})"/>` : `<rect x="${x}" y="${y}" width="8" height="8" rx="1.6"/>` }).join('') + '</svg>'
  const shell = { icon, listening: false }
  function start() {
    const h = document.querySelector('h1'), nav = document.querySelector('nav'), extra = nav?.querySelector('.extra'); if (h) h.insertAdjacentHTML('afterbegin', mark); if (!nav) return
    nav.addEventListener('click', e => { const b = e.target.closest('[id^=t-]'); if (b && !shell.listening) history.replaceState(null, '', location.pathname + location.search + '#' + b.id.slice(2)) })
    nav.querySelectorAll(':scope>button').forEach(b => { b.innerHTML = icon(b.id.slice(2)) + `<span>${b.textContent}</span>` }); if (!extra) return
    const more = Object.assign(document.createElement('button'), { id: 'more', type: 'button', innerHTML: icon('more') + '<span>More</span>' }), set = on => { extra.hidden = !on; if (on) { const t = document.getElementById('toast'); if (t?.matches(':popover-open')) t.hidePopover() } more.setAttribute('aria-expanded', on) }
    extra.id = 'extra'; more.setAttribute('aria-controls', 'extra'); extra.before(more); set(false)
    document.addEventListener('click', e => set(more.contains(e.target) && extra.hidden)); nav.addEventListener('keydown', e => { if (e.key === 'Escape' && !extra.hidden) { set(false); more.focus(); e.stopPropagation() } })
  }
  if (typeof document !== 'undefined') start()
  return shell
})()
