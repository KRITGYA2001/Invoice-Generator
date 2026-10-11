document.addEventListener("DOMContentLoaded", () => {
  setTimeout(() => {
    document.querySelectorAll(".alert").forEach((el) => {
      el.style.transition = "opacity 0.3s";
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 300);
    });
  }, 4000);
});

// In-page confirmation for hx-confirm (native confirm() is blocked in some embedded browsers).
const showConfirmDialog = (question) => {
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.style.cssText =
      "margin:auto;border:none;border-radius:12px;padding:24px;max-width:420px;width:calc(100% - 32px);box-shadow:0 20px 50px rgba(0,0,0,0.25)";
    const text = document.createElement("p");
    text.textContent = question;
    text.style.cssText = "margin:0 0 20px;font-size:14px;line-height:1.5";
    const actions = document.createElement("div");
    actions.style.cssText = "display:flex;justify-content:flex-end;gap:8px";
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn btn-secondary";
    cancelBtn.textContent = "Cancel";
    const okBtn = document.createElement("button");
    okBtn.type = "button";
    okBtn.className = "btn btn-danger";
    okBtn.textContent = "Confirm";
    actions.append(cancelBtn, okBtn);
    dialog.append(text, actions);
    document.body.appendChild(dialog);

    const close = (result) => {
      dialog.close();
      dialog.remove();
      resolve(result);
    };
    cancelBtn.addEventListener("click", () => close(false));
    okBtn.addEventListener("click", () => close(true));
    dialog.addEventListener("cancel", (ev) => {
      ev.preventDefault();
      close(false);
    });
    dialog.showModal();
    okBtn.focus();
  });
};

document.body.addEventListener("htmx:confirm", (e) => {
  if (!e.detail || !e.detail.question) {
    return;
  }
  e.preventDefault();
  showConfirmDialog(e.detail.question).then((confirmed) => {
    if (confirmed) {
      e.detail.issueRequest(true);
    }
  });
});

document.addEventListener("htmx:beforeRequest", () => {
  if (document.getElementById("page-loader")) {
    return;
  }
  const loader = document.createElement("div");
  loader.className = "page-loader";
  loader.id = "page-loader";
  document.body.appendChild(loader);
});

document.addEventListener("htmx:afterRequest", () => {
  const loader = document.getElementById("page-loader");
  if (loader) {
    loader.remove();
  }
});

window.formatIndian = (num) => {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
  }).format(num);
};
