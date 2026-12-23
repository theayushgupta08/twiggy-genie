const STRIPS = ".venues, .categories, .moods, .ideas";

/* Sideways strips have no scroll bar, so let a plain mouse drag them. */
export function dragStrips() {
  addEventListener("pointerdown", (start) => {
    if (start.pointerType !== "mouse" || start.button !== 0) return;
    const strip = (start.target as Element).closest<HTMLElement>(STRIPS);
    if (!strip || strip.scrollWidth <= strip.clientWidth) return;
    const from = strip.scrollLeft;
    let moved = false;
    const move = (e: PointerEvent) => {
      if (!moved && Math.abs(e.clientX - start.clientX) < 6) return;
      moved = true;
      // Snapping would fight the pointer.
      strip.style.scrollSnapType = "none";
      strip.scrollLeft = from - (e.clientX - start.clientX);
    };
    const still = (e: Event) => e.preventDefault();
    const click = (e: Event) => {
      // A drag must not open the card it ends on.
      e.preventDefault();
      e.stopPropagation();
    };
    const end = () => {
      removeEventListener("pointermove", move);
      removeEventListener("pointerup", end);
      removeEventListener("pointercancel", end);
      removeEventListener("dragstart", still);
      strip.style.scrollSnapType = "";
      if (!moved) return;
      addEventListener("click", click, true);
      setTimeout(() => removeEventListener("click", click, true));
    };
    addEventListener("pointermove", move);
    addEventListener("pointerup", end);
    addEventListener("pointercancel", end);
    addEventListener("dragstart", still);
  });
}
