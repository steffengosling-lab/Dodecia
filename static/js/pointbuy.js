// Live point-buy for character creation. The server validates again on submit.
(function () {
  var dataEl = document.getElementById("pointbuy-data");
  if (!dataEl) return;
  var data = JSON.parse(dataEl.textContent);
  var selects = Array.prototype.slice.call(document.querySelectorAll('select[name^="tier_"]'));
  var spent = document.getElementById("pb-spent");
  var budget = document.getElementById("pb-budget");
  var left = document.getElementById("pb-left");
  var box = document.getElementById("pointbuy");
  var submit = document.getElementById("submit-character");
  var occupation = document.getElementById("id_occupation");
  budget.textContent = data.budget;

  function update() {
    var total = selects.reduce(function (sum, s) { return sum + (data.costs[s.value] || 0); }, 0);
    spent.textContent = total;
    var remaining = data.budget - total;
    box.classList.toggle("is-over", remaining < 0);
    left.textContent = remaining >= 0 ? remaining + " left" : Math.abs(remaining) + " over budget";
    if (submit) submit.disabled = remaining < 0;
  }

  if (occupation) {
    occupation.addEventListener("change", function () {
      var preset = data.presets[occupation.value] || {};
      selects.forEach(function (s) {
        var slug = s.name.replace("tier_", "");
        s.value = preset[slug] || data.beginner;
      });
      update();
    });
  }
  selects.forEach(function (s) { s.addEventListener("change", update); });
  update();
})();
