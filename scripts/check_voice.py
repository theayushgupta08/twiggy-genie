"""Hold a spoken conversation with the real chat endpoint and an isolated demo.

The fake phone fails the check if the microphone is ever on while Genie speaks.
"""

import os
from shutil import which

from playwright.sync_api import expect, sync_playwright

base = os.environ.get("TWIGGY_URL", "http://localhost:5173")
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(
        executable_path=which("google-chrome") or which("chromium")
    )
    page = browser.new_page(viewport={"width": 390, "height": 845})
    page.set_default_timeout(20000)
    expect.set_options(timeout=20000)
    sent = []
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: (
            sent.append(r.post_data_json["message"])
            if r.method == "POST" and r.url.endswith("/api/chat")
            else None
        ),
    )
    page.add_init_script("""
      window.overlap=0; window.playback=null; window.rec=null
      const check=()=>{if(window.playback&&window.rec?.on)window.overlap++}
      window.SpeechRecognition=class {
        start(){this.on=true;window.rec=this;check()}
        abort(){this.on=false;this.onend()}
        stop(){this.on=false;this.onend()}
      }
      Object.defineProperty(window, 'speechSynthesis', {value:{
        speak(u){window.playback=u;check()},
        cancel(){const u=window.playback;window.playback=null;u?.onerror()}
      }})
      window.words=(text,final=true,confidence=.98)=>rec.onresult({results:[{0:{transcript:text,confidence},isFinal:final}]})
      // Read every sentence of the reply to its end.
      window.finish=()=>{let all=[];while(playback){const u=playback;all.push(u.text);window.playback=null;u.onend()}return all.join(' ')}
    """)

    def button(text):
        return page.get_by_role("button", name=text, exact=True)

    def speaking():
        page.wait_for_function("!!playback")
        assert not page.evaluate("rec.on"), "microphone on while Genie speaks"

    def listening():
        page.wait_for_function("!playback && rec.on")

    def say(text, **more):
        listening()
        page.evaluate("([t,c])=>words(t,true,c)", [text, more.get("confidence", 0.98)])

    page.goto(base)
    button("Sign in").click()
    button("Try a demo account").click()
    composer = page.locator(".composer")
    field = composer.get_by_role("textbox")
    talk = button("Table Talk")
    expect(button("Speak")).to_be_visible()
    field.fill("hello")
    expect(talk).to_have_count(0)
    expect(button("Send message")).to_be_visible()
    field.fill("")
    expect(button("Send message")).to_have_count(0)

    # The first use asks for the language. The answer starts the conversation.
    talk.click()
    assert page.evaluate("!window.rec")
    button("हिंदी / Hinglish").click()
    listening()
    assert page.evaluate("rec.lang") == "hi-IN"
    expect(talk).to_have_attribute("aria-pressed", "true")
    if folder := os.environ.get("SHOTS"):
        page.screenshot(path=folder + "/voice-listening.png")

    # Words appear in the message box itself, and nowhere else.
    page.evaluate("words('एक पिज़्ज़ा', false)")
    expect(field).to_have_value("एक पिज़्ज़ा")
    expect(page.locator(".liveWords")).to_have_count(0)
    if folder:
        page.screenshot(path=folder + "/voice-words.png")
    # An unsure dish name continues the conversation.
    say("एक पिज़्ज़ा चाहिए", confidence=0.5)
    expect(page.locator(".mine").last).to_have_text("एक पिज़्ज़ा चाहिए")
    expect(field).to_have_value("")
    speaking()
    if folder:
        page.screenshot(path=folder + "/voice-speaking.png")
    reply = page.evaluate("finish()")
    assert not any(c in reply for c in "₹×·"), reply
    listening()

    # The room repeats the end of the reply. Nothing is sent, and it listens on.
    tail = " ".join(reply.rstrip(" .?।").split()[-3:])
    page.evaluate("t=>words(t)", tail)
    page.wait_for_function("old=>rec!==old && rec.on", arg=page.evaluate_handle("rec"))
    assert sent == ["एक पिज़्ज़ा चाहिए"], sent
    expect(talk).to_have_attribute("aria-pressed", "true")

    # Send now, without waiting for the pause.
    say("दो कर दो")
    button("Send message").click()
    speaking()
    expect(page.locator(".theirs").last).to_contain_text("2 ×")
    button("Interrupt").click()
    listening()
    assert len(sent) == 2, sent

    # The language can change in the middle of a conversation.
    button("Voice language: Hindi").click()
    page.wait_for_function("rec.on && rec.lang==='en-IN'")
    say("remove one")
    speaking()
    page.evaluate("finish()")
    # A phone's engine ends quiet sessions early and drops out now and then.
    listening()
    for error in ("no-speech", "aborted", "no-speech", "network", "no-speech", ""):
        page.evaluate(
            """e=>{window.old=rec; if(e) rec.onerror({error:e}); rec.on=false; rec.onend()}""",
            error,
        )
        page.wait_for_function("rec!==old")
    say("what is in my cart")
    speaking()
    assert len(sent) == 4, sent
    print(
        "Hindi, live words, echo, interruption and language change passed", flush=True
    )

    # The button that started Table Talk ends it.
    talk.click()
    assert page.evaluate("!playback && !rec.on")
    expect(talk).to_have_attribute("aria-pressed", "false")

    # The button on any reply reads it without turning the microphone on.
    button("Read aloud").first.click()
    assert page.evaluate("!!playback && !rec.on")
    button("Stop reading").click()
    assert page.evaluate("!playback") and len(sent) == 4

    # One message at a time, with the same button to start and stop. The language
    # is remembered, so nothing is asked again.
    button("Speak").click()
    listening()
    button("Stop voice").click()
    assert not page.evaluate("rec.on")
    button("Speak").click()
    listening()
    page.evaluate("words('order pi',false)")
    field.press("End")
    field.type("z")
    expect(field).to_have_value("order piz")
    assert not page.evaluate("rec.on") and len(sent) == 4
    assert len(page.locator(".mine").all()) == 4

    # A message spoken once is answered aloud once. "Card" is shown as "cart".
    field.fill("")
    button("Speak").click()
    say("show my card")
    speaking()
    expect(page.locator(".mine").last).to_have_text("show my cart")
    assert sent[-1] == "view cart"
    page.evaluate("finish()")
    expect(button("Speak")).to_be_visible()
    assert not page.evaluate("rec.on")
    # A typed message is answered in writing.
    field.fill("my orders")
    field.press("Enter")
    expect(page.locator(".mine")).to_have_count(6)
    expect(page.locator(".replyActions")).to_have_count(6)
    assert page.evaluate("!playback")
    # Asking for the cart keeps Table Talk going.
    talk.click()
    say("show cart")
    speaking()
    page.evaluate("finish()")
    listening()
    expect(talk).to_have_attribute("aria-pressed", "true")
    talk.click()
    assert page.evaluate("overlap") == 0
    assert not errors, errors
    print("Buttons, spoken replies, misheard cart and typing passed", flush=True)
    browser.close()
