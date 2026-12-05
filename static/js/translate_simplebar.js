// SimpleBar (third-party, bundled with Unfold) labels every scroll area with
// the English default "scrollable content". It has no Django catalog, so the
// label is rewritten after init and on dynamically loaded content.
(function () {
  function translate(root) {
    (root || document)
      .querySelectorAll(".simplebar-content-wrapper[aria-label='scrollable content']")
      .forEach(function (el) {
        el.setAttribute("aria-label", "contenido desplazable");
      });
  }

  document.addEventListener("DOMContentLoaded", function () {
    translate();
  });
  translate();

  new MutationObserver(function () {
    translate();
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
