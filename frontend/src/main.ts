import { createApp } from "vue";
import App from "./App.vue";
import "./theme-colors.css";
import "./style.css";
import "./dashboard-charts.css";
import "./controls.css";

// Text fields can match :focus-visible after a click. Keep the ring for keyboard navigation.
const keyboardNavigation = new Set(["Tab", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"]);
document.addEventListener("pointerdown", () => {
  document.documentElement.dataset.input = "pointer";
}, {capture: true, passive: true});
document.addEventListener("keydown", event => {
  if (!keyboardNavigation.has(event.key)) return;
  const isEditing = event.target instanceof Element && event.target.closest("input,textarea,[contenteditable=true]");
  if (event.key === "Tab" || !isEditing) delete document.documentElement.dataset.input;
}, {capture: true});

createApp(App).mount("#app");
