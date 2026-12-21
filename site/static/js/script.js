const menuButton = document.getElementById("menuButton");
const navLinks = document.getElementById("navLinks");

if (menuButton && navLinks) {
  menuButton.addEventListener("click", () => {
    navLinks.classList.toggle("open");
  });

  navLinks.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
      navLinks.classList.remove("open");
    });
  });
}

// Single-page navigation: a hash matching a view (e.g. "#travel") shows that
// view, any other hash shows the main view and scrolls to that section.
const views = [...document.querySelectorAll(".view")];
const baseTitle = document.title;
let currentView = null;

function route(hash, smooth) {
  const id = (hash || "").replace(/^#/, "") || "home";
  const pageView = views.find((view) => view.dataset.view === id);
  const target = pageView || views.find((view) => view.dataset.view === "home");
  const switched = target !== currentView;

  views.forEach((view) => {
    view.hidden = view !== target;
  });
  currentView = target;

  const title = target.dataset.title;
  document.title = title ? `${title} | ${baseTitle}` : baseTitle;

  document.querySelectorAll("#navLinks a").forEach((link) => {
    const active = link.getAttribute("href") === `#${target.dataset.view}`;
    link.classList.toggle("active", active && target.dataset.view !== "home");
  });

  const behavior = smooth && !switched ? "smooth" : "instant";
  const section = pageView ? null : document.getElementById(id);
  if (section) {
    section.scrollIntoView({ behavior, block: "start" });
  } else {
    window.scrollTo({ top: 0, behavior });
  }
}

document.addEventListener("click", (event) => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
  const hash = link.getAttribute("href");
  if (hash === "#") return;
  event.preventDefault();
  if (hash !== location.hash) history.pushState(null, "", hash);
  route(hash, true);
});

window.addEventListener("popstate", () => route(location.hash, false));
route(location.hash, false);

function setupSwitcher(buttonSelector, buttonAttr, panelAttr) {
  const buttons = document.querySelectorAll(buttonSelector);
  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      const key = button.dataset[buttonAttr];
      buttons.forEach((b) => {
        const active = b === button;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active);
      });
      document.querySelectorAll(`[data-${panelAttr}]`).forEach((panel) => {
        panel.hidden = panel.getAttribute(`data-${panelAttr}`) !== key;
      });
    });
  });
}

setupSwitcher(".stay-btn", "stay", "stay-panel");
setupSwitcher(".tab", "tab", "tab-panel");

// Photo pile: clicking a photo brings it to the top of the heap
const photoPile = document.getElementById("photoPile");
if (photoPile) {
  let topZ = photoPile.children.length;
  [...photoPile.children].forEach((photo, i) => {
    photo.style.zIndex = i + 1;
    photo.tabIndex = 0;
    const bringToTop = () => {
      topZ += 1;
      photo.style.zIndex = topZ;
    };
    photo.addEventListener("click", bringToTop);
    photo.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        bringToTop();
      }
    });
  });
}

// Venue photo wall and dress code boards: click a picture to view it full
// screen; previous/next stay within the group it was opened from
const lightboxGroups = ["#venueWall .wall-tile", "#dressBoards .dress-board"]
  .map((selector) => [...document.querySelectorAll(selector)])
  .filter((group) => group.length);
const lightbox = document.getElementById("lightbox");
if (lightboxGroups.length && lightbox && typeof lightbox.showModal === "function") {
  const lbImg = lightbox.querySelector("img");
  const lbCaption = lightbox.querySelector("figcaption");
  let tiles = lightboxGroups[0];
  let current = 0;

  const show = (index) => {
    current = (index + tiles.length) % tiles.length;
    const img = tiles[current].querySelector("img");
    lbImg.src = img.src;
    lbImg.alt = img.alt;
    lbCaption.innerHTML = tiles[current].querySelector("figcaption").innerHTML;
  };

  lightboxGroups.forEach((group) => {
    group.forEach((tile, i) => {
      tile.tabIndex = 0;
      tile.setAttribute("role", "button");
      const open = () => {
        tiles = group;
        show(i);
        lightbox.showModal();
      };
      tile.addEventListener("click", open);
      tile.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          open();
        }
      });
    });
  });

  lightbox.querySelector(".lightbox-prev").addEventListener("click", () => show(current - 1));
  lightbox.querySelector(".lightbox-next").addEventListener("click", () => show(current + 1));
  lightbox.querySelector(".lightbox-close").addEventListener("click", () => lightbox.close());
  // clicking the dark background (not the photo or buttons) closes it
  lightbox.addEventListener("click", (event) => {
    if (event.target === lightbox) lightbox.close();
  });
  lightbox.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") show(current - 1);
    if (event.key === "ArrowRight") show(current + 1);
  });
}

// "Staying in Strasbourg" map: the area we recommend, drawn on a real map.
// Created lazily the first time the map scrolls into view (it lives in a
// hidden view/tab until then, and Leaflet needs a visible box to size itself).
const STAY_AREA = [[48.5782, 7.74759], [48.5783, 7.74664], [48.57869, 7.74471], [48.57925, 7.74388], [48.57999, 7.74306], [48.58063, 7.74257], [48.58108, 7.74193], [48.58111, 7.74083], [48.58098, 7.74015], [48.581, 7.73992], [48.58053, 7.73858], [48.58083, 7.73833], [48.58118, 7.73835], [48.58134, 7.73825], [48.58145, 7.73834], [48.582, 7.7384], [48.5822, 7.73828], [48.5824, 7.73849], [48.58269, 7.73843], [48.58398, 7.74025], [48.58398, 7.74053], [48.58424, 7.74096], [48.58431, 7.74168], [48.58691, 7.74767], [48.58691, 7.74796], [48.58716, 7.74835], [48.58732, 7.74832], [48.58812, 7.74906], [48.58889, 7.75026], [48.58938, 7.75109], [48.58954, 7.75189], [48.58855, 7.75421], [48.58727, 7.75915], [48.58715, 7.75931], [48.58698, 7.75918], [48.58615, 7.7592], [48.58595, 7.75929], [48.5856, 7.75923], [48.58525, 7.75944], [48.58444, 7.76081], [48.5841, 7.76163], [48.58379, 7.76141], [48.58348, 7.76107], [48.58331, 7.7609], [48.58285, 7.7606], [48.58138, 7.76154], [48.57945, 7.76085], [48.57842, 7.75935], [48.57709, 7.75832], [48.57547, 7.75703], [48.57544, 7.75485], [48.57527, 7.75364], [48.57797, 7.7512], [48.57847, 7.74937], [48.57824, 7.74854]];
const STAY_PLACES = [
  { name: "Train station", at: [48.58529, 7.73392] },
  { name: "Place des Halles", at: [48.58746, 7.74238] },
  { name: "Place Kléber", at: [48.58331, 7.74596] },
  { name: "Cathedral", at: [48.58189, 7.75105] },
  { name: "Civil ceremony · Mairie", at: [48.5849, 7.75103], main: true },
];

const stayMapEl = document.getElementById("stayMap");
if (stayMapEl && window.L && "IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    observer.disconnect();

    const map = L.map(stayMapEl, { scrollWheelZoom: false, zoomSnap: 0.25 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);

    const area = L.polygon(STAY_AREA, {
      color: "#1f45c8",
      weight: 3.5,
      opacity: 0.95,
      fillColor: "#2f7be0",
      fillOpacity: 0.12,
      lineJoin: "round",
      smoothFactor: 0.5,
    }).addTo(map);

    STAY_PLACES.forEach(({ name, at, main }) => {
      L.circleMarker(at, {
        radius: main ? 9 : 6,
        color: "#fff",
        weight: main ? 3 : 2,
        fillColor: main ? "#1f45c8" : "#d8283b",
        fillOpacity: 1,
      })
        .addTo(map)
        .bindTooltip(name, {
          permanent: true,
          direction: "top",
          offset: [0, main ? -9 : -6],
          className: main ? "stay-label stay-label-main" : "stay-label",
        });
    });

    const bounds = area.getBounds().extend(STAY_PLACES[0].at);
    map.fitBounds(bounds, { padding: [52, 22] });
  });
  observer.observe(stayMapEl);
}
