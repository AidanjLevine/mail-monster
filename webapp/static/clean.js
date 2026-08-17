document.addEventListener('DOMContentLoaded', function () {
  var tables = Array.prototype.slice.call(document.querySelectorAll('.sender-table'));
  if (!tables.length) return;

  function getRows(table) {
    return Array.prototype.slice.call(table.querySelector('tbody').querySelectorAll('tr'));
  }

  var sortConfigs = {
    name: [
      { label: 'Name (A-Z)', cmp: function (a, b) { return a.dataset.name.localeCompare(b.dataset.name); } },
      { label: 'Name (Z-A)', cmp: function (a, b) { return b.dataset.name.localeCompare(a.dataset.name); } }
    ],
    date: [
      { label: 'Date (Newest first)', cmp: function (a, b) { return b.dataset.date.localeCompare(a.dataset.date); } },
      { label: 'Date (Oldest first)', cmp: function (a, b) { return a.dataset.date.localeCompare(b.dataset.date); } }
    ],
    count: [
      { label: 'Count (Most first)', cmp: function (a, b) { return Number(b.dataset.count) - Number(a.dataset.count); } },
      { label: 'Count (Fewest first)', cmp: function (a, b) { return Number(a.dataset.count) - Number(b.dataset.count); } }
    ]
  };

  // One shared set of sort controls, but each click sorts EVERY table's rows
  // independently -- the two groups never merge into a single sorted list.
  document.querySelectorAll('[data-sort]').forEach(function (btn) {
    var key = btn.dataset.sort;
    var stepIndex = -1;

    btn.addEventListener('click', function () {
      stepIndex = (stepIndex + 1) % 2;
      var config = sortConfigs[key][stepIndex];
      btn.textContent = config.label;

      tables.forEach(function (table) {
        var tbody = table.querySelector('tbody');
        var rows = getRows(table);
        rows.sort(config.cmp);
        rows.forEach(function (row) { tbody.appendChild(row); });
      });
    });
  });

  function enforceExclusivity(row, changed) {
    var archive = row.querySelector('.toggle-archive');
    var trash = row.querySelector('.toggle-trash');
    if (changed === archive && archive.checked) {
      trash.checked = false;
    } else if (changed === trash && trash.checked) {
      archive.checked = false;
    }
  }

  tables.forEach(function (table) {
    getRows(table).forEach(function (row) {
      var archive = row.querySelector('.toggle-archive');
      var trash = row.querySelector('.toggle-trash');
      archive.addEventListener('change', function () { enforceExclusivity(row, archive); });
      trash.addEventListener('change', function () { enforceExclusivity(row, trash); });
    });
  });

  // Per-group "All on/off": scoped to the specific table each button's own
  // header lives in, via closest('.sender-table') -- this is the core safety
  // property, acting on the Bulk group never touches the Other group.
  document.querySelectorAll('.col-toggle button').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var col = btn.closest('.col-toggle').dataset.col;
      var value = btn.dataset.value === 'on';
      var table = btn.closest('.sender-table');
      getRows(table).forEach(function (row) {
        var checkbox = row.querySelector('.toggle-' + col);
        // A row can now lack the unsubscribe checkbox even within the Bulk
        // table (already-unsubscribed senders show a badge instead) -- skip
        // rows that don't have this particular toggle.
        if (!checkbox) return;
        checkbox.checked = value;
        if (value && (col === 'archive' || col === 'trash')) {
          var otherClass = col === 'archive' ? '.toggle-trash' : '.toggle-archive';
          row.querySelector(otherClass).checked = false;
        }
      });
    });
  });
});
