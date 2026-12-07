/* SOLOHA — site interactions. Vanilla JS, no dependencies. */
(function () {
  "use strict";
  var CFG = window.SOLOHA || {};
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var body = document.body;
  var fmt = function (n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " грн"; };
  var track = function (event, data) { try { window.dataLayer.push(Object.assign({ event: event }, data || {})); } catch (e) {} };
  var store = {
    get: function (k, d) { try { var v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  };

  /* ---------- UTM capture (for lead attribution) ---------- */
  (function () {
    var q = new URLSearchParams(location.search), utm = {};
    ["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "gclid", "fbclid"].forEach(function (k) { if (q.get(k)) utm[k] = q.get(k); });
    if (Object.keys(utm).length) store.set("soloha_utm", utm);
  })();

  /* ---------- toast ---------- */
  var toastEl = $("[data-toast]"), toastT;
  function toast(html, ms) {
    if (!toastEl) return;
    toastEl.innerHTML = html;
    toastEl.classList.add("is-on");
    clearTimeout(toastT);
    toastT = setTimeout(function () { toastEl.classList.remove("is-on"); }, ms || 3500);
  }

  /* ---------- announcement rotator ---------- */
  $$("[data-rotator]").forEach(function (r) {
    var items = $$("span", r), i = 0;
    if (items.length < 2 || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setInterval(function () {
      var cur = items[i]; i = (i + 1) % items.length; var nxt = items[i];
      cur.classList.remove("is-on"); cur.classList.add("is-out");
      nxt.classList.remove("is-out"); nxt.classList.add("is-on");
      setTimeout(function () { cur.classList.remove("is-out"); }, 650);
    }, 4500);
  });

  /* ---------- header shadow ---------- */
  var header = $("[data-header]");
  var onScroll = function () { if (header) header.classList.toggle("is-scrolled", window.scrollY > 8); };
  window.addEventListener("scroll", onScroll, { passive: true }); onScroll();

  /* ---------- overlay stack (drawers, modals, search) ---------- */
  var openStack = [];
  function lockScroll(on) {
    if (on) { var w = window.innerWidth - document.documentElement.clientWidth; body.style.overflow = "hidden"; if (w > 0) body.style.paddingRight = w + "px"; }
    else if (!openStack.length) { body.style.overflow = ""; body.style.paddingRight = ""; }
  }
  function openLayer(el, trigger) {
    if (!el || el.classList.contains("is-open")) return;
    closeMega();
    el.classList.add("is-open");
    el.setAttribute("aria-hidden", "false");
    el._trigger = trigger || document.activeElement;
    openStack.push(el);
    lockScroll(true);
    if (el._trigger && el._trigger.setAttribute && el._trigger.hasAttribute("aria-expanded")) el._trigger.setAttribute("aria-expanded", "true");
    setTimeout(function () {
      var scope = $("[data-form-body]", el) || el;
      var f = $("[data-search-input]", el) ||
        $("input:not([type=hidden]):not([type=radio]):not([type=checkbox]):not([tabindex='-1']):not(.sr-only), select, textarea", scope) ||
        $("button.modal__close, button[data-close]", el);
      if (f) f.focus({ preventScroll: true });
    }, 60);
  }
  function closeLayer(el) {
    el = el || openStack[openStack.length - 1];
    if (!el) return;
    el.classList.remove("is-open");
    el.setAttribute("aria-hidden", "true");
    openStack = openStack.filter(function (x) { return x !== el; });
    lockScroll(false);
    if (el._trigger && el._trigger.setAttribute && el._trigger.hasAttribute("aria-expanded")) el._trigger.setAttribute("aria-expanded", "false");
    var media = $("[data-media-body]", el); if (media) setTimeout(function () { media.innerHTML = ""; }, 300);
    if (el._trigger && el._trigger.focus && document.contains(el._trigger)) el._trigger.focus({ preventScroll: true });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { if (openStack.length) closeLayer(); else closeMega(); closeDropdowns(); }
    if (e.key === "Tab" && openStack.length) {   // simple focus trap
      var el = openStack[openStack.length - 1];
      var f = $$("a[href], button:not([disabled]), input:not([type=hidden]):not([tabindex='-1']), select, textarea, [tabindex='0']", el).filter(function (x) { return x.offsetParent !== null; });
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
    if ((e.key === "/" || (e.key === "k" && (e.metaKey || e.ctrlKey))) && !/input|textarea|select/i.test(document.activeElement.tagName)) { e.preventDefault(); openSearch(); }
  });
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-close]");
    if (t) { var layer = t.closest(".drawer, .modal, .search"); if (layer) closeLayer(layer); }
  });

  /* drawers */
  $$("[data-open]").forEach(function (b) {
    b.addEventListener("click", function (e) {
      var id = b.getAttribute("data-open");
      if (id === "mnav" && b.hasAttribute("data-prevent")) e.preventDefault();
      if (id === "cart") renderCart();
      openLayer(document.getElementById(id), b);
    });
  });
  $$("[data-acc]").forEach(function (b) {
    b.addEventListener("click", function () {
      var open = b.getAttribute("aria-expanded") === "true";
      b.setAttribute("aria-expanded", String(!open));
      b.nextElementSibling.hidden = open;
    });
  });

  /* ---------- mega menu + dropdowns ---------- */
  var megaBtn = $("[data-mega]"), mega = $("[data-mega-panel]"), megaBg = $("[data-mega-backdrop]");
  function openMega() { if (!mega) return; closeDropdowns(); mega.classList.add("is-open"); megaBg.classList.add("is-on"); megaBtn.setAttribute("aria-expanded", "true"); }
  function closeMega() { if (!mega || !mega.classList.contains("is-open")) return; mega.classList.remove("is-open"); megaBg.classList.remove("is-on"); megaBtn.setAttribute("aria-expanded", "false"); }
  if (megaBtn) {
    megaBtn.addEventListener("click", function () { mega.classList.contains("is-open") ? closeMega() : openMega(); });
    megaBg.addEventListener("click", closeMega);
    $$("[data-mega-tab]").forEach(function (t) {
      var act = function () {
        $$("[data-mega-tab]").forEach(function (x) { x.classList.toggle("is-active", x === t); });
        $$(".mega__panel").forEach(function (p) { p.classList.toggle("is-active", p.id === t.getAttribute("data-mega-tab")); });
      };
      t.addEventListener("mouseenter", act); t.addEventListener("focus", act); t.addEventListener("click", act);
    });
  }
  function closeDropdowns(except) {
    $$("[data-dropdown]").forEach(function (b) { if (b === except) return; b.setAttribute("aria-expanded", "false"); var d = document.getElementById(b.getAttribute("aria-controls")); if (d) d.classList.remove("is-open"); });
  }
  $$("[data-dropdown]").forEach(function (b) {
    var d = document.getElementById(b.getAttribute("aria-controls"));
    b.addEventListener("click", function (e) { e.stopPropagation(); var open = d.classList.toggle("is-open"); b.setAttribute("aria-expanded", String(open)); closeDropdowns(b); closeMega(); });
  });
  document.addEventListener("click", function (e) { if (!e.target.closest(".dropdown")) closeDropdowns(); });

  /* ---------- phone mask + validation ---------- */
  function digits(v) { var d = (v || "").replace(/\D/g, ""); if (d.indexOf("380") === 0) d = d.slice(2); else if (d.indexOf("38") === 0 && d.length > 10) d = d.slice(2); if (d && d[0] !== "0") d = "0" + d; return d.slice(0, 10); }
  function maskPhone(v) {
    var d = digits(v); if (!d) return "";
    var out = "+38 (" + d.slice(0, 3);
    if (d.length >= 3) out += ") " + d.slice(3, 6);
    if (d.length >= 6) out += "-" + d.slice(6, 8);
    if (d.length >= 8) out += "-" + d.slice(8, 10);
    return out;
  }
  $$("[data-phone]").forEach(function (i) {
    i.addEventListener("input", function () { var pos = i.value.length; i.value = maskPhone(i.value); if (pos >= i.value.length) i.setSelectionRange(i.value.length, i.value.length); var f = i.closest(".field"); if (f && digits(i.value).length === 10) f.classList.remove("is-invalid"); });
    i.addEventListener("focus", function () { if (!i.value) i.value = "+38 (0"; });
    i.addEventListener("blur", function () { if (digits(i.value).length <= 1) i.value = ""; });
  });
  var validPhone = function (v) { return /^0\d{9}$/.test(digits(v)); };

  /* ---------- modals ---------- */
  function openModal(name, trigger) {
    var m = document.getElementById("m-" + name);
    if (!m) return;
    resetForm($("form", m));
    if (name === "lead" && trigger) {
      $("[data-lead-title]", m).textContent = trigger.getAttribute("data-lead-title") || "Безкоштовна консультація";
      $("[data-lead-sub]", m).textContent = trigger.getAttribute("data-lead-sub") || "Порівняємо моделі різних фабрик, підкажемо сильні й слабкі сторони та допоможемо вкластися в бюджет.";
      $("[data-lead-topic]", m).value = trigger.getAttribute("data-lead-topic") || "";
      $("form", m).setAttribute("data-lead-form", trigger.getAttribute("data-lead-topic") || "Консультація");
    }
    if (name === "checkout") fillCheckout();
    if (name === "quiz") quizGo($("[data-quiz]"), 0);
    openLayer(m, trigger);
    track("modal_open", { modal: name });
  }
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-modal]");
    if (t) { e.preventDefault(); var cur = t.closest(".drawer.is-open, .modal.is-open"); if (cur && t.getAttribute("data-modal") !== "") closeLayer(cur); openModal(t.getAttribute("data-modal"), t); }
  });

  /* ---------- lead forms ---------- */
  function resetForm(form) {
    if (!form || !form.hasAttribute("data-lead-form")) return;
    var b = $("[data-form-body]", form), s = $("[data-success]", form);
    if (s && !s.hidden) { form.reset(); b.hidden = false; s.hidden = true; $$(".is-invalid", form).forEach(function (x) { x.classList.remove("is-invalid"); }); }
  }
  function formPayload(form) {
    var fd = new FormData(form), data = {};
    fd.forEach(function (v, k) { if (k === "website") return; if (data[k]) data[k] += ", " + v; else data[k] = v; });
    return data;
  }
  function leadText(type, d) {
    var labels = { name: "Ім'я", phone: "Телефон", messenger: "Зв'язок", when: "Коли дзвонити", comment: "Коментар", product: "Товар", options: "Опції", cart: "Кошик", delivery: "Доставка", payment: "Оплата", date: "Дата візиту", time: "Час", topic: "Тема", q_what: "Шукає", q_size: "Розмір", q_budget: "Бюджет", q_parts: "Оплата частинами" };
    var lines = ["Заявка: " + type];
    Object.keys(d).forEach(function (k) { if (d[k]) lines.push((labels[k] || k) + ": " + d[k]); });
    lines.push("Сторінка: " + location.href);
    return lines.join("\n");
  }
  function sendLead(form) {
    var type = form.getAttribute("data-lead-form");
    var data = formPayload(form);
    var hp = form.querySelector("[name=website]");
    if (hp && hp.value) return Promise.resolve(true); // bot
    var payload = { type: type, data: data, text: leadText(type, data), page: location.href, title: document.title, utm: store.get("soloha_utm", {}), ts: new Date().toISOString() };
    var backup = store.get("soloha_leads", []); backup.push(payload); store.set("soloha_leads", backup.slice(-10));
    if (!CFG.endpoint) return Promise.reject(new Error("no endpoint"));
    var ctrl = window.AbortController ? new AbortController() : null;
    var to = setTimeout(function () { if (ctrl) ctrl.abort(); }, 12000);
    return fetch(CFG.endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { clearTimeout(to); if (!r.ok) throw new Error("HTTP " + r.status); return r.json().catch(function () { return {}; }); })
      .then(function (j) { if (j && j.ok === false) throw new Error(j.error || "failed"); return true; });
  }
  function showFallback(form) {
    var data = formPayload(form);
    var s = $("[data-success]", form);
    var text = leadText(form.getAttribute("data-lead-form"), data);
    s.innerHTML = '<div class="form-success__icon" style="background:var(--terra-50);color:var(--terra-600)"><svg class="i"><use href="#i-chat"/></svg></div>' +
      "<h3>Майже готово</h3><p class=\"muted\">Не вдалося надіслати заявку автоматично. Будь ласка, надішліть її нам у месенджер — текст уже скопійовано — або зателефонуйте.</p>" +
      '<div class="grid" style="--gap:10px;margin-top:20px"><a class="btn btn--viber btn--block" href="' + CFG.viber + '">Надіслати у Viber</a><a class="btn btn--tg btn--block" target="_blank" rel="noopener" href="' + CFG.telegram + '">Надіслати в Telegram</a><a class="btn btn--ghost btn--block" href="' + CFG.phoneHref + '">Подзвонити ' + CFG.phone + "</a></div>";
    if (navigator.clipboard) navigator.clipboard.writeText(text).catch(function () {});
  }
  $$("form[data-lead-form]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var phone = $("[data-phone]", form);
      if (phone && !validPhone(phone.value)) {
        var f = phone.closest(".field"); f.classList.add("is-invalid"); phone.focus();
        if (form.hasAttribute("data-quiz")) quizGo(form, 3);
        return;
      }
      var btn = $("[type=submit]", form);
      btn.classList.add("is-loading"); btn.disabled = true;
      var done = function (ok) {
        btn.classList.remove("is-loading"); btn.disabled = false;
        var b = $("[data-form-body]", form), s = $("[data-success]", form);
        if (!ok) showFallback(form);
        b.hidden = true; s.hidden = false; s.focus && s.focus();
        if (ok) {
          track("generate_lead", { form: form.getAttribute("data-lead-form") });
          if (form.getAttribute("data-lead-form") === "Замовлення з кошика") { cart = []; saveCart(); }
        }
      };
      sendLead(form).then(function () { done(true); }, function () { done(false); });
    });
  });

  /* ---------- quiz ---------- */
  function quizGo(form, i) {
    if (!form) return;
    var steps = $$("[data-step]", form); i = Math.max(0, Math.min(i, steps.length - 1));
    form._step = i;
    steps.forEach(function (s, k) { s.classList.toggle("is-active", k === i); });
    $$(".quiz__progress i", form).forEach(function (b, k) { b.classList.toggle("is-on", k <= i); });
    $("[data-quiz-prev]", form).hidden = i === 0;
    $("[data-quiz-next]", form).hidden = i === steps.length - 1;
    $("[data-quiz-count]", form).textContent = "Крок " + (i + 1) + " з " + steps.length;
    var first = $("input:checked, input:not([type=hidden]):not(.sr-only)", steps[i]); if (first && form.closest(".is-open")) first.focus({ preventScroll: true });
  }
  $$("[data-quiz]").forEach(function (form) {
    form._step = 0;
    $("[data-quiz-next]", form).addEventListener("click", function () { quizGo(form, form._step + 1); track("quiz_step", { step: form._step + 1 }); });
    $("[data-quiz-prev]", form).addEventListener("click", function () { quizGo(form, form._step - 1); });
    $$("[data-step] input[type=radio]", form).forEach(function (r) {
      r.addEventListener("change", function () { setTimeout(function () { if (r.closest("[data-step]").classList.contains("is-active") && form._step < 3) quizGo(form, form._step + 1); }, 220); });
    });
  });

  /* ---------- cart ---------- */
  var cart = store.get("soloha_cart", []);
  function saveCart() { store.set("soloha_cart", cart); updateBadge(); renderCart(); }
  function updateBadge() {
    var n = cart.reduce(function (s, i) { return s + i.q; }, 0);
    $$("[data-cart-count]").forEach(function (b) { b.textContent = n; b.hidden = !n; });
  }
  function addToCart(item) {
    var key = item.id + "|" + (item.o || "");
    var ex = cart.filter(function (c) { return c.k === key; })[0];
    if (ex) ex.q++; else cart.push(Object.assign({ k: key, q: 1 }, item));
    saveCart();
    toast('Додано в кошик · <a href="#" data-open-cart>Оформити</a>');
    track("add_to_cart", { item: item.n, price: item.p });
  }
  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-open-cart]")) { e.preventDefault(); toastEl.classList.remove("is-on"); renderCart(); openLayer(document.getElementById("cart")); }
  });
  function renderCart() {
    var bodyEl = $("[data-cart-body]"), foot = $("[data-cart-foot]");
    if (!bodyEl) return;
    if (!cart.length) {
      bodyEl.innerHTML = '<div class="cart-empty"><svg class="i"><use href="#i-bag"/></svg><p><b style="color:var(--graphite)">Кошик порожній</b></p><p class="small" style="margin-top:6px">Додайте товари з каталогу або залиште заявку на підбір.</p><button class="btn btn--dark" type="button" data-modal="quiz" style="margin-top:18px">Підібрати з менеджером</button></div>';
      foot.hidden = true; return;
    }
    var total = 0;
    bodyEl.innerHTML = cart.map(function (c, idx) {
      total += c.p * c.q;
      return '<div class="cart-item"><img src="' + c.i + '" alt="" width="72" height="72"><div><a href="' + c.u + '"><b>' + esc(c.n) + "</b></a>" + (c.o ? "<small>" + esc(c.o) + "</small>" : "") +
        '<div class="qty"><button type="button" data-q="-1" data-i="' + idx + '" aria-label="Менше"><svg class="i i--sm"><use href="#i-minus"/></svg></button><span>' + c.q + '</span><button type="button" data-q="1" data-i="' + idx + '" aria-label="Більше"><svg class="i i--sm"><use href="#i-plus"/></svg></button></div></div>' +
        '<div class="cart-item__price">' + fmt(c.p * c.q) + '<br><button class="cart-item__rm" type="button" data-rm="' + idx + '">Видалити</button></div></div>';
    }).join("");
    $("[data-cart-total]").textContent = fmt(total);
    foot.hidden = false;
  }
  document.addEventListener("click", function (e) {
    var q = e.target.closest("[data-q]"), rm = e.target.closest("[data-rm]");
    if (q) { var it = cart[+q.getAttribute("data-i")]; it.q = Math.max(1, it.q + (+q.getAttribute("data-q"))); saveCart(); }
    if (rm) { cart.splice(+rm.getAttribute("data-rm"), 1); saveCart(); }
  });
  function fillCheckout() {
    var sum = $("[data-checkout-summary]"), total = 0;
    var lines = cart.map(function (c) { total += c.p * c.q; return c.n + (c.o ? " [" + c.o + "]" : "") + " × " + c.q + " = " + fmt(c.p * c.q); });
    $("[data-checkout-cart]").value = lines.join("; ") + " | Разом: " + fmt(total);
    sum.innerHTML = cart.length ? '<img src="' + cart[0].i + '" alt=""><div><b>' + cart.length + " " + plural(cart.length, "товар", "товари", "товарів") + " на суму " + fmt(total) + "</b><span>" + esc(cart.map(function (c) { return c.n; }).join(", ")).slice(0, 140) + "</span></div>" : "<div><b>Кошик порожній</b></div>";
  }
  function plural(n, a, b, c) { n = Math.abs(n) % 100; var n1 = n % 10; if (n > 10 && n < 20) return c; if (n1 > 1 && n1 < 5) return b; if (n1 === 1) return a; return c; }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  updateBadge();

  /* ---------- quick order from cards ---------- */
  function openOrder(item, trigger) {
    var m = document.getElementById("m-order");
    resetForm($("form", m));
    $("[data-order-product]", m).innerHTML = '<img src="' + item.i + '" alt=""><div><b>' + esc(item.n) + "</b><span>" + fmt(item.p) + (item.o ? " · " + esc(item.o) : "") + "</span></div>";
    $("[data-order-name]", m).value = item.n + " — " + fmt(item.p) + " (" + (item.uAbs || location.href) + ")";
    $("[data-order-options]", m).value = item.o || "";
    openLayer(m, trigger);
    track("quick_order_open", { item: item.n });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-quick]");
    if (!b) return;
    e.preventDefault();
    var item = JSON.parse(b.getAttribute("data-quick"));
    item.uAbs = new URL(item.u, location.href).href;
    openOrder(item, b);
  });

  /* ---------- product page ---------- */
  var pp = $("[data-product-page]");
  if (pp) {
    var base = +pp.getAttribute("data-price");
    var calc = function () {
      var delta = 0, chosen = [];
      $$("[data-options] select").forEach(function (s) { var o = s.options[s.selectedIndex]; delta += +o.getAttribute("data-delta"); chosen.push(s.getAttribute("data-label").replace(/^Оберіть\s*/i, "") + ": " + o.getAttribute("data-name")); });
      $$("[data-options] input[type=radio]:checked").forEach(function (r) { delta += +r.getAttribute("data-delta"); chosen.push(r.getAttribute("data-label").replace(/^Оберіть\s*/i, "") + ": " + r.getAttribute("data-name")); });
      var price = base + delta;
      $$("[data-price-now]").forEach(function (el) { el.textContent = fmt(price); });
      var parts = $("[data-parts]"); if (parts) parts.textContent = "5 × " + fmt(Math.ceil(price / 5));
      return { price: price, opts: chosen.join("; ") };
    };
    $$("[data-options] select, [data-options] input").forEach(function (el) { el.addEventListener("change", calc); });
    var item = function () { var c = calc(); return { id: pp.getAttribute("data-id"), n: pp.getAttribute("data-name"), p: c.price, i: pp.getAttribute("data-img"), u: pp.getAttribute("data-url"), uAbs: location.href, o: c.opts }; };
    $$("[data-order-now]").forEach(function (b) { b.addEventListener("click", function () { openOrder(item(), b); }); });
    $$("[data-add-cart]").forEach(function (b) { b.addEventListener("click", function () { addToCart(item()); }); });
    track("view_item", { item: pp.getAttribute("data-name"), price: base });

    // sticky buy bar
    var sb = $("[data-sticky-buy]"), ctas = $(".buybox__ctas");
    if (sb && ctas && "IntersectionObserver" in window) {
      new IntersectionObserver(function (en) {
        var show = !en[0].isIntersecting && en[0].boundingClientRect.top < 0;
        sb.classList.toggle("is-on", show); sb.setAttribute("aria-hidden", String(!show));
        $("button", sb).tabIndex = show ? 0 : -1;
      }).observe(ctas);
    }

    // gallery
    var g = $("[data-gallery]");
    if (g) {
      var main = $("[data-gallery-main]", g), thumbs = $$(".gallery__thumb", g), gi = 0;
      var show = function (i) {
        if (!thumbs.length) return;
        gi = (i + thumbs.length) % thumbs.length;
        main.style.opacity = ".3";
        var src = thumbs[gi].getAttribute("data-src"), im = new Image();
        im.onload = im.onerror = function () { main.src = src; main.style.opacity = "1"; };
        im.src = src;
        thumbs.forEach(function (t, k) { t.setAttribute("aria-selected", String(k === gi)); });
      };
      thumbs.forEach(function (t, k) { t.addEventListener("click", function () { show(k); }); });
      var pv = $("[data-gallery-prev]", g), nx = $("[data-gallery-next]", g);
      if (pv) pv.addEventListener("click", function () { show(gi - 1); });
      if (nx) nx.addEventListener("click", function () { show(gi + 1); });
      var x0 = null;
      main.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
      main.addEventListener("touchend", function (e) { if (x0 === null) return; var dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 40) show(gi + (dx < 0 ? 1 : -1)); x0 = null; });
      main.style.cursor = "zoom-in";
      main.addEventListener("click", function () { openMedia('<img src="' + main.src + '" alt="' + esc(main.alt) + '" style="background:#fff">'); });
    }
  }

  /* ---------- media (lightbox / video) ---------- */
  function openMedia(html, trigger) {
    var m = document.getElementById("m-media");
    $("[data-media-body]", m).innerHTML = html;
    openLayer(m, trigger);
  }
  function yt(id) { return '<div style="position:relative;aspect-ratio:16/9"><iframe src="https://www.youtube-nocookie.com/embed/' + encodeURIComponent(id) + '?autoplay=1&rel=0" title="Відео" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen style="position:absolute;inset:0;width:100%;height:100%;border:0"></iframe></div>'; }
  document.addEventListener("click", function (e) {
    var lb = e.target.closest("[data-lightbox]"), v = e.target.closest("[data-video]"), vi = e.target.closest("[data-video-inline]");
    if (lb) { openMedia('<img src="' + lb.getAttribute("data-lightbox") + '" alt="">', lb); }
    if (v) { openMedia(yt(v.getAttribute("data-video")), v); track("video_play", {}); }
    if (vi) { var box = vi.parentNode; box.innerHTML = yt(vi.getAttribute("data-video-inline")).replace('position:relative;aspect-ratio:16/9', 'position:absolute;inset:0'); track("video_play", {}); }
  });

  /* ---------- tabs ---------- */
  $$("[data-tabs]").forEach(function (wrap) {
    var tabs = $$("[role=tab]", wrap);
    var sel = function (t, focus) {
      tabs.forEach(function (x) {
        var on = x === t; x.setAttribute("aria-selected", String(on)); x.tabIndex = on ? 0 : -1;
        var p = document.getElementById(x.getAttribute("aria-controls")); if (p) p.hidden = !on;
      });
      if (focus) t.focus();
      updateRails(wrap);
    };
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { sel(t); });
      t.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight") sel(tabs[(i + 1) % tabs.length], true);
        if (e.key === "ArrowLeft") sel(tabs[(i - 1 + tabs.length) % tabs.length], true);
      });
    });
  });

  /* ---------- rails ---------- */
  function visibleRail(scope) { return $$("[data-rail]", scope).filter(function (r) { return !r.hidden; })[0]; }
  function updateRails(scope) {
    var r = visibleRail(scope); if (!r) return;
    var p = $("[data-rail-prev]", scope), n = $("[data-rail-next]", scope);
    if (!p || !n) return;
    p.disabled = r.scrollLeft < 8;
    n.disabled = r.scrollLeft + r.clientWidth >= r.scrollWidth - 8;
  }
  $$("[data-rail-prev]").forEach(function (p) {
    var scope = p.closest("section") || document;
    var n = $("[data-rail-next]", scope);
    var go = function (d) { var r = visibleRail(scope); if (r) r.scrollBy({ left: d * r.clientWidth * 0.9, behavior: "smooth" }); };
    p.addEventListener("click", function () { go(-1); });
    if (n) n.addEventListener("click", function () { go(1); });
    $$("[data-rail]", scope).forEach(function (r) { r.addEventListener("scroll", function () { updateRails(scope); }, { passive: true }); });
    updateRails(scope);
    window.addEventListener("resize", function () { updateRails(scope); });
  });

  /* ---------- catalog filters & sorting ---------- */
  var cat = $("[data-catalog]");
  if (cat) {
    var grid = $("[data-grid]", cat), cards = $$("[data-product]", grid), keep = $("[data-keep]", grid), empty = $("[data-empty]", grid);
    var original = cards.slice();
    var filters = $("#filters");
    var apply = function () {
      var checks = {}, n = 0;
      $$("[data-filter]:checked", cat).forEach(function (c) { (checks[c.getAttribute("data-filter")] = checks[c.getAttribute("data-filter")] || []).push(c.value); n++; });
      var min = +($("[data-filter-min]", cat).value || 0), max = +($("[data-filter-max]", cat).value || 0);
      if (min || max) n++;
      var shown = 0;
      cards.forEach(function (c) {
        var ok = true, price = +c.getAttribute("data-price");
        if (min && price < min) ok = false;
        if (max && price > max) ok = false;
        Object.keys(checks).forEach(function (k) {
          var vals = checks[k], v;
          if (k === "showroom") v = c.getAttribute("data-showroom") === "1" ? "1" : "";
          else if (k === "stock") v = c.getAttribute("data-stock");
          else if (k === "sale") v = +c.getAttribute("data-discount") > 0 ? "1" : "";
          else if (k === "brand") v = c.getAttribute("data-brand");
          else v = c.getAttribute("data-f-" + k);
          if (vals.indexOf(v) < 0) ok = false;
        });
        c.hidden = !ok; if (ok) shown++;
      });
      $$("[data-count]").forEach(function (el) { el.textContent = shown; });
      $$("[data-count-btn]").forEach(function (el) { el.textContent = "(" + shown + ")"; });
      var fc = $("[data-filter-count]"); if (fc) { fc.textContent = n; fc.hidden = !n; }
      if (empty) empty.hidden = shown > 0;
      if (keep) keep.hidden = shown < 6;
    };
    var sort = function () {
      var v = $("[data-sort]", cat).value, list = original.slice();
      if (v === "price-asc") list.sort(function (a, b) { return a.getAttribute("data-price") - b.getAttribute("data-price"); });
      if (v === "price-desc") list.sort(function (a, b) { return b.getAttribute("data-price") - a.getAttribute("data-price"); });
      if (v === "discount") list.sort(function (a, b) { return b.getAttribute("data-discount") - a.getAttribute("data-discount"); });
      list.forEach(function (c, i) { grid.insertBefore(c, empty); if (i === 4 && keep) grid.insertBefore(keep, empty); });
      cards = list;
    };
    cat.addEventListener("change", function (e) { if (e.target.matches("[data-sort]")) sort(); else apply(); });
    cat.addEventListener("input", function (e) { if (e.target.matches("[data-filter-min],[data-filter-max]")) apply(); });
    $$("[data-filters-reset]").forEach(function (b) { b.addEventListener("click", function () { $$("[data-filter]", cat).forEach(function (c) { c.checked = false; }); $$("[data-filter-min],[data-filter-max]", cat).forEach(function (i) { i.value = ""; }); apply(); }); });
    $$("[data-filters-open]").forEach(function (b) { b.addEventListener("click", function () { filters.classList.add("is-open"); body.style.overflow = "hidden"; $("[data-filters-close]", filters).focus(); }); });
    $$("[data-filters-close]").forEach(function (b) { b.addEventListener("click", function () { filters.classList.remove("is-open"); body.style.overflow = ""; }); });
    apply();
  }

  /* ---------- search ---------- */
  var searchEl = document.getElementById("search"), sIndex = null, sInput = $("[data-search-input]"), sRes = $("[data-search-results]"), sInitial = sRes ? sRes.innerHTML : "";
  function openSearch(trigger) {
    openLayer(searchEl, trigger);
    if (!sIndex) fetch(CFG.root + "data/search.json").then(function (r) { return r.json(); }).then(function (j) { sIndex = j; if (sInput.value) runSearch(); }).catch(function () {});
  }
  function norm(s) { return (s || "").toLowerCase().replace(/[ʼ'’`]/g, "").replace(/ё/g, "е").replace(/[*×x]/g, " ").replace(/\s+/g, " ").trim(); }
  function runSearch() {
    var q = norm(sInput.value);
    if (!q) { sRes.innerHTML = sInitial; return; }
    if (!sIndex) { sRes.innerHTML = '<p class="search__hint">Завантаження…</p>'; return; }
    var toks = q.split(" ").map(function (t) { return t.length > 4 ? t.slice(0, t.length - 1) : t; });
    var res = sIndex.filter(function (p) { var h = norm(p.n + " " + p.c + " " + p.b); return toks.every(function (t) { return h.indexOf(t) >= 0; }); }).slice(0, 24);
    track("search", { search_term: q });
    if (!res.length) {
      sRes.innerHTML = '<p class="search__hint">На сайті нічого не знайшли за запитом «' + esc(sInput.value) + '». Це лише частина асортименту — менеджер знайде потрібне в каталогах фабрик.</p><div class="cluster" style="margin-top:14px"><button class="btn" type="button" data-modal="lead" data-lead-topic="Пошук: ' + esc(sInput.value) + '" data-lead-title="Знайдемо для вас «' + esc(sInput.value) + '»" data-lead-sub="Залиште контакти — менеджер підбере варіанти з повного асортименту фабрик.">Знайти з менеджером</button><a class="btn btn--viber" href="' + CFG.viber + '">Viber</a></div>';
      return;
    }
    sRes.innerHTML = '<p class="search__hint">Знайдено: ' + res.length + (res.length === 24 ? "+" : "") + '</p><div class="search__list">' + res.map(function (p) {
      return '<a class="sres" href="' + CFG.root + p.u + '"><img src="' + CFG.root + p.i + '" alt="" width="56" height="56" loading="lazy"><div><b>' + esc(p.n) + "</b><span>" + fmt(p.p) + "</span></div></a>";
    }).join("") + "</div>";
  }
  if (searchEl) {
    $$("[data-open-search]").forEach(function (b) { b.addEventListener("click", function () { openSearch(b); }); });
    var st; sInput.addEventListener("input", function () { clearTimeout(st); st = setTimeout(runSearch, 120); });
    sRes.addEventListener("click", function (e) { var c = e.target.closest("[data-search-q]"); if (c) { sInput.value = c.getAttribute("data-search-q"); runSearch(); sInput.focus(); } });
  }

  /* ---------- FAQ accordions ---------- */
  $$("[data-faq]").forEach(function (b) { b.addEventListener("click", function () { b.setAttribute("aria-expanded", String(b.getAttribute("aria-expanded") !== "true")); }); });

  /* ---------- collapsible SEO text ---------- */
  $$("[data-collapse]").forEach(function (el) {
    var btn = el.parentNode.querySelector("[data-collapse-toggle]");
    if (el.scrollHeight < 420) { if (btn) btn.hidden = true; return; }
    el.style.maxHeight = "260px"; el.style.overflow = "hidden"; el.style.maskImage = el.style.webkitMaskImage = "linear-gradient(#000 60%, transparent)";
    btn.addEventListener("click", function () { el.style.maxHeight = ""; el.style.maskImage = el.style.webkitMaskImage = ""; btn.hidden = true; });
  });

  /* ---------- paged lists (reviews) ---------- */
  $$("[data-paged]").forEach(function (list) {
    var per = +list.getAttribute("data-paged"), items = $$(":scope > *", list), shown = per, more = list.parentNode.querySelector("[data-more]");
    var upd = function () { items.forEach(function (it, i) { it.hidden = i >= shown; }); if (more) more.hidden = shown >= items.length; };
    if (more) more.addEventListener("click", function () { shown += per * 2; upd(); });
    upd();
  });

  /* ---------- lazy map ---------- */
  $$("[data-map-load]").forEach(function (b) {
    b.addEventListener("click", function () { var m = b.closest("[data-map]"); m.innerHTML = '<iframe src="' + m.getAttribute("data-map") + '" title="Шоурум SOLOHA на карті" loading="lazy" referrerpolicy="no-referrer-when-downgrade" allowfullscreen></iframe>'; });
  });

  /* ---------- copy ---------- */
  $$("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () { var v = b.getAttribute("data-copy"); (navigator.clipboard ? navigator.clipboard.writeText(v) : Promise.reject()).then(function () { toast("Скопійовано: " + esc(v)); }, function () { toast(esc(v)); }); });
  });

  /* ---------- date min ---------- */
  $$("[data-min-today]").forEach(function (i) { var d = new Date(); i.min = d.toISOString().slice(0, 10); });

  /* ---------- click tracking ---------- */
  document.addEventListener("click", function (e) { var t = e.target.closest("[data-track]"); if (t) track("contact_click", { channel: t.getAttribute("data-track") }); });

  /* ---------- reveal on scroll ---------- */
  var rev = $$(".reveal");
  if ("IntersectionObserver" in window && rev.length) {
    var io = new IntersectionObserver(function (en) { en.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add("is-in"); io.unobserve(x.target); } }); }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    rev.forEach(function (r) { io.observe(r); });
    // fast scrolls / anchor jumps can skip elements: reveal everything already passed
    var revTick = 0;
    window.addEventListener("scroll", function () {
      if (revTick) return; revTick = requestAnimationFrame(function () {
        revTick = 0;
        rev = rev.filter(function (r) { if (r.classList.contains("is-in")) return false; if (r.getBoundingClientRect().top < innerHeight) { r.classList.add("is-in"); io.unobserve(r); return false; } return true; });
      });
    }, { passive: true });
  } else rev.forEach(function (r) { r.classList.add("is-in"); });
})();
