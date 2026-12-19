// FinGame: небольшие улучшения интерфейса без внешних зависимостей.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".alert-close").forEach((button) => {
    button.addEventListener("click", () => {
      const alert = button.closest(".alert");
      if (alert) alert.remove();
    });
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "Точно продолжить?";
      if (!window.confirm(message)) event.preventDefault();
    });
  });

  const toastStack = ensureToastStack();

  function ensureToastStack() {
    let stack = document.querySelector(".toast-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.className = "toast-stack";
      stack.setAttribute("aria-live", "polite");
      document.body.appendChild(stack);
    }
    return stack;
  }

  function showToast(message, kind = "ok") {
    const toast = document.createElement("div");
    toast.className = `toast ${kind === "err" ? "err" : ""}`.trim();
    toast.setAttribute("role", kind === "err" ? "alert" : "status");
    toast.textContent = message;
    toastStack.appendChild(toast);
    window.setTimeout(() => {
      toast.classList.add("leaving");
      window.setTimeout(() => toast.remove(), 220);
    }, 3600);
  }

  function updateCoins(coins) {
    if (typeof coins !== "number") return;
    document.querySelectorAll("[data-coins]").forEach((node) => {
      node.textContent = String(coins);
    });
  }

  // Забрать награду за задание без перезагрузки и без прыжка страницы наверх.
  document.querySelectorAll("form[data-claim-task]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector("button");
      if (button) button.disabled = true;
      try {
        const response = await fetch(form.getAttribute("data-api-url") || form.action, {
          method: "POST",
          headers: { Accept: "application/json" },
          credentials: "same-origin",
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
          showToast(data.detail || "Не получилось забрать награду", "err");
          if (button) button.disabled = false;
          return;
        }
        updateCoins(data.coins);
        const item = form.closest(".task-item");
        if (item) {
          item.classList.remove("is-done");
          item.classList.add("is-claimed");
          const reward = form.closest(".task-reward");
          if (reward) {
            const state = document.createElement("span");
            state.className = "task-state claimed";
            state.textContent = "Получено ✓";
            form.replaceWith(state);
          }
        }
        const title = form.getAttribute("data-claim-title") || "Задание";
        showToast(`«${title}»: +${data.reward} 🪙. Теперь у тебя ${data.coins} монет!`);
      } catch (error) {
        // Сеть недоступна — пусть форма отправится обычным способом.
        form.submit();
      }
    });
  });
});
