(function () {
  // The site root is the folder above this script's assets/ folder. Taking it from the script's own URL, not from
  // page text, keeps every link and fetch below on this site.
  var script = document.currentScript;
  var root = script && script.src ? new URL("../", script.src).href : "./";

  // The whole menu folds on narrow screens; keep it open where the sidebar has room.
  var menu = document.querySelector(".docs-menu");
  if (menu && window.matchMedia) {
    var wide = window.matchMedia("(min-width: 861px)");
    var sync = function () { menu.open = wide.matches; };
    sync();
    if (wide.addEventListener) wide.addEventListener("change", sync);
  }

  var input = document.getElementById("docs-search");
  if (!input) return;
  var box = input.parentElement;
  box.style.position = "relative";
  var list = document.createElement("ul");
  list.id = "docs-search-results";
  list.className = "docs-search-results";
  list.setAttribute("role", "listbox");
  list.hidden = true;
  box.appendChild(list);

  var index = null;
  var loading = null;
  function load() {
    if (index || loading) return loading;
    loading = fetch(root + "docs/search-index.json")
      .then(function (r) { return r.json(); })
      .then(function (data) { index = data; return data; })
      .catch(function () { index = []; return index; });
    return loading;
  }

  function score(text, terms) {
    var lower = text.toLowerCase();
    for (var i = 0; i < terms.length; i++) {
      if (lower.indexOf(terms[i]) === -1) return false;
    }
    return true;
  }

  // The guide and the technical docs are two parts. Answers from the part the reader is in come first.
  var part = document.body.getAttribute("data-part") || "guide";
  function search(query) {
    var terms = query.toLowerCase().split(/\s+/).filter(Boolean);
    var here = [], there = [];
    if (!terms.length) return here;
    function add(page, result) { (page.p === part ? here : there).push(result); }
    index.forEach(function (page) {
      if (score(page.t, terms)) add(page, { title: page.t, where: page.g, url: page.u });
    });
    index.forEach(function (page) {
      page.h.forEach(function (h) {
        if (score(h[0], terms)) add(page, { title: h[0], where: page.g + " / " + page.t, url: page.u + "#" + h[1] });
      });
    });
    index.forEach(function (page) {
      var found = here.concat(there).some(function (r) { return r.url.split("#")[0] === page.u; });
      if (page.w && !found && score(page.w, terms)) add(page, { title: page.t, where: page.g, url: page.u });
    });
    return here.slice(0, 12).concat(there.slice(0, here.length ? 4 : 12));
  }

  function render() {
    var query = input.value.trim();
    list.innerHTML = "";
    if (!query) { list.hidden = true; return; }
    var results = search(query);
    if (!results.length) {
      var empty = document.createElement("li");
      empty.className = "empty";
      empty.textContent = "No page matches “" + query + "”.";
      list.appendChild(empty);
    }
    results.forEach(function (r) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = root + r.url;
      a.setAttribute("role", "option");
      a.textContent = r.title;
      var small = document.createElement("small");
      small.textContent = r.where;
      a.appendChild(small);
      li.appendChild(a);
      list.appendChild(li);
    });
    list.hidden = false;
  }

  input.addEventListener("focus", load);
  input.addEventListener("input", function () {
    if (index) render(); else load().then(render);
  });
  input.addEventListener("keydown", function (e) {
    var links = list.querySelectorAll("a");
    if (e.key === "ArrowDown" && links.length) { e.preventDefault(); links[0].focus(); }
    if (e.key === "Enter" && links.length) { e.preventDefault(); window.location.href = links[0].href; }
    if (e.key === "Escape") { list.hidden = true; }
  });
  list.addEventListener("keydown", function (e) {
    var links = Array.prototype.slice.call(list.querySelectorAll("a"));
    var i = links.indexOf(document.activeElement);
    if (e.key === "ArrowDown" && i < links.length - 1) { e.preventDefault(); links[i + 1].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); if (i > 0) links[i - 1].focus(); else input.focus(); }
    if (e.key === "Escape") { list.hidden = true; input.focus(); }
  });
  document.addEventListener("click", function (e) {
    if (!box.contains(e.target)) list.hidden = true;
  });
})();
