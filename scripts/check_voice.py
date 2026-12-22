"""Exercise overlapping speech events with the real chat endpoint and an isolated demo."""

import os
from shutil import which

from playwright.sync_api import expect, sync_playwright

base = os.environ.get("TWIGGY_URL", "http://localhost:5173")
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(
        executable_path=which("google-chrome") or which("chromium")
    )
    page = browser.new_page(viewport={"width": 390, "height": 845})
    page.set_default_timeout(90000)
    expect.set_options(timeout=90000)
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
      window.SpeechRecognition=class {
        start(){window.rec=this}
        abort(){this.onend()}
        stop(){this.onend()}
      }
      Object.defineProperty(window, 'speechSynthesis', {value:{
        speak(u){window.playback=u},
        cancel(){const u=window.playback;window.playback=null;u?.onerror()}
      }})
      window.words=(text,final=true)=>rec.onresult({results:[{0:{transcript:text,confidence:.98},isFinal:final}]})
    """)

    def button(text):
        return page.get_by_role("button", name=text, exact=True)

    page.goto(base)
    button("Sign in").click()
    button("Try a demo account").click()
    composer = page.locator(".composer")
    expect(composer.get_by_label("Speak", exact=True)).to_be_visible()
    expect(page.get_by_label("Voice language")).to_have_count(0)
    field = composer.get_by_role("textbox")
    field.fill("hello")
    expect(button("Table Talk")).to_have_count(0)
    expect(button("Send message")).to_be_visible()
    field.fill("")
    expect(button("Send message")).to_have_count(0)
    expect(composer.get_by_label("Table Talk")).to_be_visible()
    button("Table Talk").click()
    page.evaluate("words('Order a vegetarian pizza')")
    button("Interrupt").wait_for()
    # A phone hears its own speaker, so sound alone must not stop the reply.
    assert page.evaluate("""()=>{
      window.prior=playback; window.first=rec
      rec.onspeechstart()
      words(playback.text.split(' ').slice(0,2).join(' '),false)
      return playback===prior && rec===first
    }""")
    # Words that are not in the reply stop it at once, even with a late callback.
    assert page.evaluate("""()=>{
      words('make',false)
      const stopped=playback===null
      prior.onend()
      return stopped && playback===null && rec===first
    }""")
    expect(page.locator(".liveWords")).to_have_text("make")
    assert len(sent) == 1
    page.evaluate("words('make it two')")
    expect(page.locator(".mine").last).to_have_text("make it two")
    button("Interrupt").wait_for()
    assert sent == ["Order a vegetarian pizza", "make it two"]
    print(
        "Speech onset, late callback, live captions and complete follow-up passed",
        flush=True,
    )
    # Sentences follow one another, without on-screen shorthand.
    lines = page.evaluate("""()=>{
      const first=playback
      first.onend()
      return [first.text, playback.text, first===playback]
    }""")
    assert not lines[2] and not any(c in "".join(lines[:2]) for c in "₹×·"), lines
    # A finished echo is ignored. Playback goes on and nothing is sent.
    page.evaluate("()=>{window.reply=playback; words(playback.text)}")
    page.wait_for_timeout(2200)
    assert page.evaluate("playback===reply")
    expect(page.locator(".voice [role=status]")).to_have_text("Speak to interrupt")
    assert len(sent) == 2
    page.evaluate("words('view cart')")
    button("Interrupt").wait_for()
    button("Interrupt").click()
    expect(page.locator(".voice [role=status]")).to_have_text("Listening…")
    button("End Table Talk").click()
    assert page.evaluate("!playback")
    assert len(sent) == 3 and not errors, errors
    # The button on any reply reads it without turning the microphone on.
    page.get_by_role("button", name="Read aloud", exact=True).first.click()
    assert page.evaluate("!!playback")
    page.get_by_role("button", name="Stop reading").click()
    assert page.evaluate("!playback") and len(sent) == 3
    # A phone's engine ends quiet sessions early and drops out now and then.
    button("Table Talk").click()
    for error in ("no-speech", "aborted", "no-speech", "network", "no-speech", ""):
        page.evaluate(
            """e=>{window.old=rec; if(e) rec.onerror({error:e}); rec.onend()}""", error
        )
        page.wait_for_function("rec!==old")
    expect(button("End Table Talk")).to_be_visible()
    page.evaluate("words('view cart')")
    button("Interrupt").wait_for()
    assert len(sent) == 4
    button("End Table Talk").click()
    print("Echo suppression, manual interruption and Stop voice passed", flush=True)
    browser.close()
