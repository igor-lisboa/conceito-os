/* Input masks and the caption counter (DLV-010, SM-01 layout patterns).
   Masks only change how a value is typed and shown; the server still reads and checks what is sent.
   - data-mask="phone" | "cnpj" | "money" on an input (money is shown as R$ 1.234,56).
   - data-counter on a textarea: a live character count. Labels come from data-counter-one and
     data-counter-other ("__COUNT__" is replaced by the number), so they stay translatable.
   Without JavaScript the fields still work as plain text. */
(function (root) {
  function digitsOf(value) {
    return String(value || "").replace(/\D/g, "");
  }

  function withMarks(digits, marks) {
    var out = "";
    for (var i = 0; i < digits.length; i++) {
      if (marks[i]) out += marks[i];
      out += digits.charAt(i);
    }
    return out;
  }

  function phone(value) {
    var digits = digitsOf(value).slice(0, 11);
    if (digits.length === 0) return "";
    if (digits.length < 3) return "(" + digits;
    var local = digits.slice(2);
    var split = local.length > 8 ? 5 : 4;
    var area = "(" + digits.slice(0, 2) + ") ";
    if (local.length <= split) return area + local;
    return area + local.slice(0, split) + "-" + local.slice(split);
  }

  function cnpj(value) {
    return withMarks(digitsOf(value).slice(0, 14), { 2: ".", 5: ".", 8: "/", 12: "-" });
  }

  // Cash-register style: the digits typed are the cents, so "150000" becomes 1.500,00.
  function money(value) {
    var digits = digitsOf(value).replace(/^0+(?=\d)/, "");
    if (digits === "") return "";
    if (digits.length < 3) digits = digits.padStart(3, "0");
    var whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return whole + "," + digits.slice(-2);
  }

  var MASKS = { phone: phone, cnpj: cnpj, money: money };

  // Phone shapes by calling code (Igor, 2026-12-28: the mask follows the country selected). "#" takes a digit;
  // the other characters show only when a digit follows them. These are a proposal (PROPOSAL): Brazil keeps its
  // own shape, and a country with no entry is typed as plain digits. Mobile shapes are approximate.
  var PHONE_PATTERNS = {
    "1": "(###) ###-####", "44": "#### ######", "351": "### ### ###", "34": "### ### ###",
    "33": "# ## ## ## ##", "49": "### #######", "39": "### ### ####", "54": "## ####-####",
    "56": "# #### ####", "57": "### ### ####", "52": "## #### ####"
  };

  function byPattern(digits, pattern) {
    var out = "";
    var used = 0;
    for (var i = 0; i < pattern.length && used < digits.length; i++) {
      if (pattern.charAt(i) === "#") {
        out += digits.charAt(used);
        used++;
      } else {
        out += pattern.charAt(i);
      }
    }
    return out;
  }

  // The mask for a calling code, or null when the country has no shape (its numbers are typed as they are).
  function phoneFor(dial) {
    if (dial === "55") return phone;
    var pattern = PHONE_PATTERNS[dial];
    if (!pattern) return null;
    return function (value) {
      return byPattern(digitsOf(value), pattern);
    };
  }


  function counterText(template, count) {
    return template.replace("__COUNT__", String(count));
  }

  var api = { phone: phone, cnpj: cnpj, money: money, counterText: counterText, byPattern: byPattern, phoneFor: phoneFor };

  if (typeof document === "undefined") {
    // Loaded by the test runner, not by a page.
    if (typeof module !== "undefined") module.exports = api;
    return;
  }

  // A phone number is shaped as Brazilian only when the country selector just before it is Brazil (+55),
  // and a number typed with its own "+" is never reshaped (UXC-02, DLV-217).
  function brazilSelector(input) {
    if (!input.hasAttribute("data-phone-number")) return null;
    var select = input.previousElementSibling;
    return select && select.tagName === "SELECT" ? select : null;
  }

  // A field can be masked only while another field of its form says so (Igor, 2026-12-28): the company
  // document is the CNPJ mask only when the company's country is Brazil (data-mask-country names the field,
  // data-mask-country-value is the value that turns the mask on). Any other country keeps plain text.
  function gateOf(input) {
    var name = input.getAttribute("data-mask-country");
    if (!name || !input.form) return null;
    return input.form.querySelector('[name="' + name + '"]');
  }

  function applyMask(input) {
    var mask = MASKS[input.getAttribute("data-mask")];
    if (!mask) return;
    var country = brazilSelector(input);
    var gate = gateOf(input);
    var gateValue = input.getAttribute("data-mask-country-value");
    // The mask in use: a phone follows the country selector; any other field has one fixed mask.
    function current() {
      return country ? phoneFor(country.value) : mask;
    }
    function active() {
      if (gate && gate.value !== gateValue) return false;
      return input.value.trim().charAt(0) !== "+" && current() !== null;
    }
    input.addEventListener("input", function () {
      if (!active()) return;
      var formatted = current()(input.value);
      if (formatted !== input.value) input.value = formatted;
    });
    if (country) {
      country.addEventListener("change", function () {
        if (active()) input.value = current()(input.value);
      });
    }
    if (gate) {
      gate.addEventListener("change", function () {
        if (active()) input.value = current()(input.value);
      });
    }
    if (input.value && active()) input.value = current()(input.value);
  }

  function applyCounter(textarea) {
    var note = document.createElement("p");
    note.className = "form-help caption-counter";
    textarea.insertAdjacentElement("afterend", note);
    function show() {
      var count = textarea.value.length;
      var one = textarea.getAttribute("data-counter-one") || "";
      var other = textarea.getAttribute("data-counter-other") || "";
      note.textContent = counterText(count === 1 ? one : other, count);
    }
    textarea.addEventListener("input", show);
    show();
  }

  function init() {
    document.querySelectorAll("input[data-mask]").forEach(applyMask);
    document.querySelectorAll("textarea[data-counter]").forEach(applyCounter);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  root.ConceitoMasks = api;
})(typeof window !== "undefined" ? window : this);
