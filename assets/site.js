(function () {
  var KEY = "weektrail.lang";
  function pick() {
    try { var s = localStorage.getItem(KEY); if (s === "en" || s === "zh") return s; } catch (e) {}
    var n = (navigator.language || "en").toLowerCase();
    return n.indexOf("zh") === 0 ? "zh" : "en";
  }
  function apply(lang) {
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    var t = document.querySelector("title");
    if (t) {
      var v = t.getAttribute(lang === "zh" ? "data-title-zh" : "data-title-en");
      if (v) t.textContent = v;
    }
    var btns = document.querySelectorAll(".lang-toggle button");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", btns[i].getAttribute("data-lang") === lang ? "true" : "false");
    }
  }
  document.addEventListener("DOMContentLoaded", function () {
    apply(pick());
    var btns = document.querySelectorAll(".lang-toggle button");
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener("click", function () {
        var lang = this.getAttribute("data-lang");
        try { localStorage.setItem(KEY, lang); } catch (e) {}
        apply(lang);
      });
    }
  });
})();
