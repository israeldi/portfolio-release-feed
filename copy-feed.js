"use strict";

if (navigator.clipboard?.writeText) {
  const status = document.querySelector("#feed-status");
  for (const button of document.querySelectorAll(".feed-copy")) {
    const link = button.previousElementSibling;
    button.hidden = false;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(link.href);
        status.textContent = "Feed URL copied.";
      } catch {
        status.textContent = "Copy the URL from the feed link using your browser menu.";
      }
    });
  }
}
