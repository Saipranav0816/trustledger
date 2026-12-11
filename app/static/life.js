/* Gentle motion: reveal on scroll, count-up numbers, button ripple. Off with "reduce motion". */
(function(){
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var bar = document.querySelector('.topbar');
  if (bar) { var onScroll = function(){ bar.classList.toggle('is-scrolled', window.scrollY > 8); }; onScroll(); window.addEventListener('scroll', onScroll, {passive: true}); }
  if (!('IntersectionObserver' in window) || reduce) { document.querySelectorAll('[data-reveal]').forEach(function(el){ el.classList.add('in'); }); }
  if (reduce) { document.querySelectorAll('svg.art').forEach(function(s){ if (s.pauseAnimations) s.pauseAnimations(); }); return; }
  document.documentElement.classList.add('js');
  // 1. Cards, steps, stats and tasks slide in as they come into view
  var items = document.querySelectorAll('.page .card, .page .step, .page .stat, .page .task, .page .ph, .page table.audit, .page .section-title');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function(es){ es.forEach(function(e){ if (e.isIntersecting){ e.target.classList.add('in'); io.unobserve(e.target); } }); }, {threshold: .08});
    items.forEach(function(el, i){ if (el.hasAttribute('data-reveal')) return; el.classList.add('reveal'); el.style.transitionDelay = Math.min((i % 6) * 70, 350) + 'ms'; io.observe(el); });
    document.querySelectorAll('[data-reveal]').forEach(function(el){ io.observe(el); });
  }
  // 2. Money and counts count up (only plain numbers like "₹12,345", "40%", "17")
  function countUp(el){
    var t = el.textContent.trim(), m = t.match(/^(₹\s?)?([\d,]+)(%)?$/); if (!m) return;
    var end = parseInt(m[2].replace(/,/g, ''), 10); if (!end || end < 2) return;
    var pre = m[1] || '', suf = m[3] || '', start = null, dur = 1100;
    function fmt(n){ return pre ? n.toLocaleString('en-IN') : String(n); }
    function step(ts){ if (!start) start = ts; var p = Math.min((ts - start) / dur, 1), e = 1 - Math.pow(1 - p, 3);
      el.textContent = pre + fmt(Math.round(end * e)) + suf; if (p < 1) requestAnimationFrame(step); else el.textContent = t; }
    requestAnimationFrame(step);
  }
  // never on payment, receipt or tax pages: an amount being paid must always show the real number
  var payPage = /^\/(donate|receipt|give|tax|wall)/.test(location.pathname);
  // Only animate explicitly designated non-authoritative decorative counts.
  var nums = payPage ? [] : document.querySelectorAll('[data-count-decorative]');
  if ('IntersectionObserver' in window) {
    var io2 = new IntersectionObserver(function(es){ es.forEach(function(e){ if (e.isIntersecting){ countUp(e.target); io2.unobserve(e.target); } }); }, {threshold: .5});
    nums.forEach(function(el){ io2.observe(el); });
  }
  // 3. Ripple where a button is pressed
  document.addEventListener('pointerdown', function(ev){
    var b = ev.target.closest && ev.target.closest('.btn, .btn-ghost'); if (!b) return;
    var r = b.getBoundingClientRect(), s = Math.max(r.width, r.height), d = document.createElement('span');
    d.className = 'ripple'; d.style.width = d.style.height = s + 'px';
    d.style.left = (ev.clientX - r.left - s / 2) + 'px'; d.style.top = (ev.clientY - r.top - s / 2) + 'px';
    b.appendChild(d); setTimeout(function(){ d.remove(); }, 650);
  });
})();
