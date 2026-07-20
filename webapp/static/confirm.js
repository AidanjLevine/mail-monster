document.addEventListener('DOMContentLoaded', function () {
  var input = document.getElementById('typed_trash');
  var btn = document.getElementById('confirm-btn');
  if (!input || !btn) return;

  input.addEventListener('input', function () {
    btn.disabled = input.value !== 'TRASH';
  });
});
