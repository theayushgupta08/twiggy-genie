type Stage = "approval" | "placement" | "shopping" | "switch" | "search";
export function command(raw: string, confidence: number, stage: Stage) {
  const text = raw
    .trim()
    .toLowerCase()
    .replace(/[.!?।]+$/, "");
  if (!text) return { action: "repeat" };
  if (/^(stop speaking|stop|pause|रुको|बस करो|chup|mute)$/.test(text))
    return { action: "stop" };
  if (/^(repeat|read that again|say that again|दोहराओ|phir se)$/.test(text))
    return { action: "repeat" };
  if (/^(close genie|minimi[sz]e|बंद करो|band karo)$/.test(text))
    return { action: "close" };
  if (
    /^(track my order|track order|orders|ऑर्डर दिखाओ|order dikhao)$/.test(text)
  )
    return { action: "orders" };
  if (/^(show (me )?(the )?menu|explore menu|मेनू दिखाओ|menu dikhao)$/.test(text))
    return { action: "menu" };
  if (
    /^(show vegetarian food|veg only|शाकाहारी खाना दिखाओ|veg dikhao)$/.test(
      text,
    )
  )
    return { action: "veg" };
  if (/^(show (me )?(my )?cart|कार्ट दिखाओ|cart dikhao)$/.test(text))
    return { action: "cart" };
  if (confidence > 0 && confidence < 0.7) return { action: "check" };
  const explicit =
    stage === "approval"
      ? /^(approve amount|approve budget|राशि मंजूर है|amount approve karo)$/
      : /^(place (my |the )?order|ऑर्डर कर दो|order kar do)$/;
  if (stage === "approval" || stage === "placement") {
    if (explicit.test(text) && confidence >= 0.8)
      return { action: "send", value: "yes" };
    if (/^(no|cancel|keep shopping|नहीं|nahi)$/.test(text))
      return { action: "send", value: "no" };
    return { action: "check" };
  }
  if (/^(add (the )?second( one)?|दूसरा जोड़ो|dusra add karo)$/.test(text))
    return { action: "send", value: "Add option 2" };
  if (/^(add (the )?third( one)?|तीसरा जोड़ो|teesra add karo)$/.test(text))
    return { action: "send", value: "Add option 3" };
  if (/^(add (the )?first( one)?|पहला जोड़ो|pehla add karo)$/.test(text))
    return { action: "send", value: "Add option 1" };
  if (
    /^(review (my )?order|बस इतना|bas itna|i’m done|i am done|i'm done|checkout)$/.test(
      text,
    )
  )
    return { action: "send", value: "review my order" };
  if (/^(what's in my cart|cart batao|कार्ट में क्या है)$/.test(text))
    return { action: "send", value: "view cart" };
  if (/^(remove (the )?last item|आखिरी हटाओ|last hatao)$/.test(text))
    return { action: "send", value: "remove last item" };
  if (
    /^(yes|yes please|confirm|haan|han|हाँ|हां|जी हाँ|add something else)$/.test(
      text,
    )
  )
    return stage === "shopping"
      ? { action: "send", value: "yes" }
      : { action: "check" };
  return { action: "send", value: raw };
}
