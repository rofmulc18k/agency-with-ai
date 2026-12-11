const links = [...document.querySelectorAll("[data-lecture]")];
const contents = document.getElementById("contents");
const toggle = document.querySelector(".contents-toggle");
const heading = document.getElementById("lecture-heading");
const moduleLabel = document.getElementById("lecture-module");
const standalone = document.getElementById("standalone");
const player = document.getElementById("player");
const mobile = window.matchMedia("(max-width: 760px)");
const pageTitle = document.title;

function setContents(open) {
  contents.toggleAttribute("data-collapsed", !open);
  toggle.setAttribute("aria-expanded", String(open));
}

function showLecture() {
  const lecture = location.hash.slice(1);
  const link = links.find(link => link.dataset.lecture === lecture) || links[0];
  const title = link.dataset.title;
  const url = link.getAttribute("href");
  const frame = player.querySelector("iframe");
  if (frame.getAttribute("src") !== url) {
    const nextFrame = frame.cloneNode(false);
    nextFrame.setAttribute("src", url);
    nextFrame.title = title;
    frame.replaceWith(nextFrame);
  }

  for (const entry of links) {
    if (entry === link) entry.setAttribute("aria-current", "page");
    else entry.removeAttribute("aria-current");
  }
  heading.textContent = title;
  moduleLabel.textContent = link.closest("section").querySelector("h3").textContent;
  standalone.setAttribute("href", url);
  document.title = `${title} · ${pageTitle}`;
}

for (const link of links) {
  link.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    const hash = `#${link.dataset.lecture}`;
    if (location.hash !== hash) history.pushState(null, "", hash);
    showLecture();
    if (mobile.matches) setContents(false);
    heading.focus();
  });
}

toggle.addEventListener("click", () => setContents(toggle.getAttribute("aria-expanded") === "false"));
document.querySelector(".skip").addEventListener("click", event => {
  event.preventDefault();
  heading.focus();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && mobile.matches && toggle.getAttribute("aria-expanded") === "true") {
    setContents(false);
    toggle.focus();
  }
});
window.addEventListener("popstate", showLecture);
window.addEventListener("hashchange", showLecture);
setContents(false);
toggle.hidden = false;
showLecture();
