"use strict";
(() => {
  const form = document.getElementById("aa-form");
  if (!form) return;
  const question = document.getElementById("aa-question");
  const scope = document.getElementById("aa-case");
  const counter = document.getElementById("aa-counter");
  const button = document.getElementById("aa-submit");
  const loading = document.getElementById("aa-loading");
  const update = () => { counter.textContent = question.value.length + "/600"; };
  question.addEventListener("input", update);
  document.querySelectorAll(".aa-prompts button").forEach(prompt => {
    prompt.addEventListener("click", () => {
      question.value = prompt.dataset.question;
      if (prompt.dataset.case && !scope.value) scope.focus();
      else question.focus();
      update();
    });
  });
  form.addEventListener("submit", () => {
    button.disabled = true;
    button.querySelector("span").textContent = "Investigating…";
    loading.hidden = false;
  });
  window.addEventListener("pageshow", () => {
    button.disabled = false;
    button.querySelector("span").textContent = "Investigate";
    loading.hidden = true;
    update();
  });
  update();
})();
