// Install with a classic script and <twiggy-genie>. No dependencies or global credentials.
(() => {
  if (customElements.get("twiggy-genie")) return;
  const origin = new URL(document.currentScript.src).origin;
  const copy = {
    en: [
      "Ask Genie",
      "Tell me what you’re craving.",
      "Message Genie",
      "Send",
      "Review my order",
      "Approve amount",
      "Place order",
      "Keep shopping",
      "Sign in",
      "I couldn’t finish. Check your cart and orders before retrying.",
      "Demo only · No charge or real delivery",
      "Close",
    ],
    hi: [
      "जिनी से पूछें",
      "आज क्या खाने का मन है?",
      "जिनी को लिखें",
      "भेजें",
      "ऑर्डर देखें",
      "राशि स्वीकारें",
      "ऑर्डर करें",
      "और जोड़ें",
      "साइन इन करें",
      "कृपया दोबारा कोशिश करने से पहले अपने ऑर्डर देखें।",
      "डेमो · कोई भुगतान या डिलीवरी नहीं",
      "बंद करें",
    ],
    hinglish: [
      "Genie se poochho",
      "Kya khaane ka mann hai?",
      "Genie ko likho",
      "Bhejo",
      "Order dekho",
      "Amount manzoor",
      "Order karo",
      "Aur jodo",
      "Sign in",
      "Pehle cart aur orders check karein.",
      "Demo · Payment ya delivery nahi hogi",
      "Band karo",
    ],
  };
  const style = `
   :host{all:initial;--bg:#ffffff;--fg:#17291b;--soft:#e6f4d6;position:fixed;right:18px;bottom:calc(18px + env(safe-area-inset-bottom));z-index:9999;font:500 15px/1.5 system-ui,sans-serif;color:var(--fg)}
   :host([theme=dark]){--bg:#18261b;--fg:#eef6e8;--soft:#243921}
   :host([side=left]){left:18px;right:auto}
   *{box-sizing:border-box}
   [hidden]{display:none!important}
   button,a,input{font:inherit;padding:10px 15px;border-radius:24px;background:var(--soft);color:inherit;border:0;cursor:pointer}
   button:hover{filter:brightness(.92)}
   button:disabled{opacity:.65;cursor:wait}
   .launch,header,form,footer{display:flex;align-items:center;gap:8px}
   .launch,section{box-shadow:0 10px 42px #17291b40;background:var(--bg);border:1px solid #5b735950}
   .launch{font-weight:750;border-radius:36px;padding:7px 18px 7px 9px}
   img{width:44px;height:44px}
   header b{margin-right:auto}
   section{border-radius:26px;width:min(375px,100vw - 36px);height:min(570px,100dvh - 48px);display:flex;flex-direction:column;padding:16px;gap:10px}
   div{overflow:auto;flex:1;min-height:0;overscroll-behavior:contain}
   p{white-space:pre-wrap;overflow-wrap:anywhere;max-width:92%;margin:8px 0;padding:12px 15px;background:var(--soft);border-radius:18px 18px 18px 4px}
   .me,form button,footer button:first-child{background:#187a35;color:white}
   .me{margin-left:auto;width:fit-content;border-radius:18px 18px 4px}
   input{min-width:0;flex:1;cursor:text}
   footer{flex-wrap:wrap;font-size:14px}
   small{text-align:center}
   @media(prefers-reduced-motion:no-preference){p,section{animation:appear .25s ease-out}@keyframes appear{from{transform:translateY(6px);opacity:.5}}}
  `;
  class Twiggy extends HTMLElement {
    #controller;
    #chat;
    #reset;
    #open;
    #close;
    reset() {
      this.#reset?.();
    }
    open() {
      this.#open?.();
    }
    close() {
      this.#close?.();
    }
    disconnectedCallback() {
      this.#reset?.();
    }
    connectedCallback() {
      if (this.shadowRoot) return;
      const root = this.attachShadow({ mode: "open" });
      const lang = this.getAttribute("language");
      const t = copy[Object.hasOwn(copy, lang) ? lang : "en"];
      const add = (parent, tag, text = "") => {
        const el = document.createElement(tag);
        el.textContent = text;
        parent.append(el);
        return el;
      };
      const logo = (parent) => {
        const img = add(parent, "img");
        img.alt = "";
        img.src = origin + "/genie.svg";
      };
      add(root, "style", style);
      const launch = add(root, "button");
      launch.className = "launch";
      launch.setAttribute("aria-expanded", "false");
      logo(launch);
      add(launch, "span", t[0]);
      const panel = add(root, "section");
      panel.hidden = true;
      panel.setAttribute("aria-label", t[0]);
      const header = add(panel, "header");
      logo(header);
      add(header, "b", "Twiggy Genie");
      const close = add(header, "button", "×");
      close.setAttribute("aria-label", t[11]);
      const log = add(panel, "div");
      log.setAttribute("role", "log");
      add(log, "p", t[1]);
      const actions = add(panel, "footer");
      const form = add(panel, "form");
      const input = add(form, "input");
      input.placeholder = t[2];
      input.setAttribute("aria-label", t[2]);
      input.maxLength = 500;
      input.required = true;
      const submit = add(form, "button", t[3]);
      add(panel, "small", t[10]);
      this.#open = () => {
        if (origin !== location.origin && !this.hasAttribute("proxy-path")) {
          window.open(origin + "/genie", "_blank", "noopener,noreferrer");
          return;
        }
        launch.hidden = true;
        launch.setAttribute("aria-expanded", "true");
        panel.hidden = false;
        input.focus();
      };
      this.#close = () => {
        panel.hidden = true;
        launch.hidden = false;
        launch.setAttribute("aria-expanded", "false");
        launch.focus();
      };
      launch.onclick = this.#open;
      close.onclick = this.#close;
      panel.onkeydown = (event) => {
        if (event.key === "Escape") this.close();
      };
      function lock(value) {
        input.disabled = submit.disabled = value;
      }
      this.#reset = () => {
        this.#controller?.abort();
        this.#controller = undefined;
        this.#chat = undefined;
        log.replaceChildren();
        actions.replaceChildren();
        input.value = "";
        lock(false);
        add(log, "p", t[1]);
        this.close();
      };
      const send = async (message, label = message) => {
        if (!message.trim() || this.#controller) return;
        const ctrl = new AbortController();
        this.#controller = ctrl;
        input.value = "";
        lock(true);
        actions.replaceChildren();
        add(log, "p", label).className = "me";
        const reply = add(log, "p", "…");
        log.scrollTop = log.scrollHeight;
        try {
          const path = this.getAttribute("proxy-path") ?? "/api/chat";
          if (!/^\/[a-zA-Z0-9_/-]+$/.test(path) || path.includes("//"))
            throw Error();
          const response = await fetch(path, {
            method: "POST",
            credentials: "same-origin",
            mode: "same-origin",
            redirect: "error",
            signal: ctrl.signal,
            headers: { "Content-Type": "application/json", "X-Twiggy": "web" },
            body: JSON.stringify({
              conversation_id: this.#chat ?? null,
              message,
            }),
          });
          if (ctrl.signal.aborted) return;
          if (response.status === 401) {
            reply.textContent = t[8];
            const login = add(actions, "a", t[8]);
            login.href = "/login";
            return;
          }
          if (!response.ok || !response.body) throw Error();
          const stream = response.body
            .pipeThrough(new TextDecoderStream())
            .getReader();
          let buffer = "",
            turn,
            answer = "";
          while (true) {
            const { value, done } = await stream.read();
            if (ctrl.signal.aborted) return;
            if (done) break;
            buffer += value;
            const events = buffer.split("\n\n");
            buffer = events.pop();
            for (const line of events) {
              if (!line.startsWith("data: ")) continue;
              const event = JSON.parse(line.slice(6));
              if (event.id) this.#chat = event.id;
              if (event.delta) {
                answer += event.delta;
                reply.textContent = answer;
              }
              if (event.turn) turn = event.turn;
            }
            log.scrollTop = log.scrollHeight;
          }
          if (!turn || !turn.answer) throw Error();
          reply.textContent = turn.answer;
          const action = (label, text) => {
            add(actions, "button", label).onclick = () => send(text, label);
          };
          if (turn.shopping) action(t[4], "review my order");
          if (turn.pending) {
            action(turn.approval ? t[5] : t[6], "yes");
            action(t[7], "no");
          }
          for (const dish of turn.cards || []) {
            if (dish.option)
              action(
                dish.name + " · ₹" + dish.price_inr * dish.quantity,
                "Add option " + dish.option,
              );
          }
          this.dispatchEvent(
            new CustomEvent("twiggy-update", {
              bubbles: true,
              detail: {
                shopping: !!turn.shopping,
                pending: !!turn.pending,
                placed: turn.tools.some(
                  (x) => x.name === "place_order" && x.ok,
                ),
              },
            }),
          );
        } catch {
          if (!ctrl.signal.aborted) reply.textContent = t[9];
        } finally {
          if (this.#controller === ctrl) {
            this.#controller = undefined;
            lock(false);
            log.scrollTop = log.scrollHeight;
            if (!panel.hidden) input.focus();
          }
        }
      };
      form.onsubmit = (event) => {
        event.preventDefault();
        void send(input.value);
      };
    }
  }
  customElements.define("twiggy-genie", Twiggy);
})();
