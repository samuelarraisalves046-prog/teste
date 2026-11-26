// Menus suspensos (os links continuam sendo HTML comum, legíveis pelo Google)
document.addEventListener('DOMContentLoaded', function () {
  function fechar() {
    document.querySelectorAll('.dropdown.active').forEach(function (d) { d.classList.remove('active'); });
  }
  document.querySelectorAll('.dropdown-toggle').forEach(function (t) {
    t.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var d = t.closest('.dropdown');
      var aberto = d.classList.contains('active');
      fechar();
      if (!aberto) d.classList.add('active');
    });
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.dropdown')) fechar();
  });
  // Destaca o curso ativo
  var p = window.location.pathname;
  document.querySelectorAll('.curso-link').forEach(function (a) {
    if (a.getAttribute('href') === p) a.classList.add('active');
  });
});
