"use strict";

if (navigator.clipboard?.writeText) {
  const spanish = document.documentElement.lang === "es";
  const status = document.querySelector("#feed-status");
  for (const button of document.querySelectorAll(".feed-copy")) {
    const link = button.previousElementSibling;
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(link.href);
        status.textContent = spanish ? "Enlace copiado." : "Feed URL copied.";
      } catch {
        status.textContent = spanish ? "Copia el enlace desde el menú de tu navegador."
          : "Copy the URL from the feed link using your browser menu.";
      }
    });
  }
}
