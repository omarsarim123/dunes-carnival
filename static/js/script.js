// Shared behaviour for every page.
(function () {
  // Auto-dismiss flash messages after a few seconds (errors stay).
  document.querySelectorAll('.flash.ok').forEach(function (el) {
    setTimeout(function () { el.style.display = 'none'; }, 5000);
  });

  // Uppercase ticket codes typed into search boxes / manual entry.
  document.querySelectorAll('input[placeholder^="DIS-"]').forEach(function (el) {
    el.addEventListener('input', function () { el.value = el.value.toUpperCase(); });
  });
})();
