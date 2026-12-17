// dash-lite: a small stand-in for the Claude dashboard runtime, so dashboard/index.html
// runs as a static page (GitHub Pages). It covers what the page uses:
//   dash.data(id)        -> { status: 'loading' | 'ok' | 'error', data }
//   dash.draw(name, def) -> register a drawing (a function, or { mount, update })
//   dash.draw(name)      -> redraw every [data-draw="name"] element
//   dash.calc(id, { inputs, fn }) -> a dataset computed from other datasets
// Datasets: "towns" is data/dashboard_towns.json; "map_<muni_id>" is data/maps/map_<muni_id>.json.
(function () {
  'use strict';
  const draws = new Map();
  const mounted = new WeakMap();
  const cache = new Map();
  const calcs = new Map();
  const memo = new Map();

  function urlFor(id) {
    if (id === 'towns') return 'data/dashboard_towns.json';
    if (/^map_\d+$/.test(id)) return 'data/maps/' + id + '.json';
    return null;
  }

  function load(id) {
    const url = urlFor(id);
    if (!url) { cache.set(id, { status: 'error', data: null }); return; }
    cache.set(id, { status: 'loading', data: null });
    fetch(url)
      .then((r) => { if (!r.ok) throw new Error(url + ': HTTP ' + r.status); return r.json(); })
      .then((j) => { cache.set(id, { status: 'ok', data: Array.isArray(j) ? j : j.rows }); })
      .catch((e) => { console.error('dash-lite: could not load', id, e); cache.set(id, { status: 'error', data: null }); })
      .finally(scheduleAll);
  }

  function data(id) {
    const c = calcs.get(id);
    if (c) {
      const ins = (c.inputs || []).map(data);
      const bad = ins.find((x) => x.status !== 'ok');
      if (bad) return { status: bad.status, data: null };
      const prev = memo.get(id);
      if (prev && prev.ins.length === ins.length && prev.ins.every((x, i) => x === ins[i].data)) return prev.out;
      let out;
      try { out = { status: 'ok', data: c.fn(...ins.map((x) => x.data)) }; }
      catch (e) { console.error('dash-lite: calc failed', id, e); out = { status: 'error', data: null }; }
      memo.set(id, { ins: ins.map((x) => x.data), out });
      return out;
    }
    if (!cache.has(id)) load(id);
    return cache.get(id);
  }

  function run(name) {
    const def = draws.get(name);
    if (!def) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
      try {
        if (typeof def === 'function') { def(el); return; }
        if (!mounted.has(el)) { el.replaceChildren(); mounted.set(el, def.mount(el)); }
        def.update(el, mounted.get(el));
      } catch (e) {
        console.error('dash-lite: drawing "' + name + '" failed', e);
      }
    });
  }

  let pending = false;
  function scheduleAll() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; draws.forEach((_, n) => run(n)); });
  }

  window.dash = {
    data,
    draw(name, def) {
      if (def === undefined) { run(name); return; }
      draws.set(name, def);
      scheduleAll();
    },
    calc(id, def) { calcs.set(id, def); memo.delete(id); },
  };
})();
