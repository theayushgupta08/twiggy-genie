const decisions = new Set(["approval", "placement", "switch"]);
type Stage = "approval" | "placement" | "shopping" | "switch" | "search";
export function command(raw: string, confidence: number, stage: Stage) {
  // Phones write some Hindi letters with a dot and some without. Drop the dot.
  const text = raw
    .normalize("NFC")
    .replace(/\u093c/g, "")
    .trim()
    .toLowerCase()
    .replace(/[.!?।]+$/, "");
  if (!text) return { action: "repeat" };
  if (
    /^(stop speaking|stop|pause|रुको|रुक जाओ|स्टॉप|बस करो|चुप|chup|mute)$/.test(
      text,
    )
  )
    return { action: "stop" };
  if (
    /^(repeat|read that again|say that again|दोहराओ|फिर से|फिर से बोलो|phir se)$/.test(
      text,
    )
  )
    return { action: "repeat" };
  if (/^(close genie|minimi[sz]e|बंद करो|band karo)$/.test(text))
    return { action: "close" };
  if (
    /^(track my order|track order|orders|ऑर्डर दिखाओ|मेरे ऑर्डर दिखाओ|ट्रैक माय ऑर्डर|order dikhao)$/.test(
      text,
    )
  )
    return { action: "orders" };
  if (
    /^(show (me )?(the )?menu|explore menu|मेनू दिखाओ|मेन्यू दिखाओ|शो मेन्यू|शो मी द मेन्यू|menu dikhao)$/.test(
      text,
    )
  )
    return { action: "menu" };
  if (
    /^(show vegetarian food|veg only|शाकाहारी खाना दिखाओ|veg dikhao)$/.test(
      text,
    )
  )
    return { action: "veg" };
  if (
    /^(show (me )?(my )?cart|कार्ट दिखाओ|मेरा कार्ट दिखाओ|शो कार्ट|शो माय कार्ट|cart dikhao)$/.test(
      text,
    )
  )
    return { action: "cart" };
  // A doubtful dish name only fills a cart that is shown and easy to change.
  // Decisions about money, or about giving up a cart, need to be heard clearly.
  if (confidence > 0 && confidence < 0.7 && decisions.has(stage))
    return { action: "check" };
  const explicit =
    stage === "approval"
      ? /^(approve amount|approve budget|राशि मंजूर है|हाँ राशि मंजूर है|अमाउंट अप्रूव करो|अप्रूव अमाउंट|amount approve karo)$/
      : /^(place (my |the )?order|ऑर्डर कर दो|ऑर्डर कर दीजिए|ऑर्डर करो|ऑर्डर प्लेस करो|ऑर्डर प्लेस कर दो|प्लेस ऑर्डर|प्लेस माय ऑर्डर|order kar do)$/;
  if (stage === "approval" || stage === "placement") {
    if (explicit.test(text) && confidence >= 0.8)
      return { action: "send", value: "yes" };
    if (/^(no|cancel|keep shopping|नहीं|नही|नो|कैंसिल|रहने दो|nahi)$/.test(text))
      return { action: "send", value: "no" };
    return { action: "check" };
  }
  if (
    /^(add (the )?second( one)?|दूसरा जोडो|दूसरा वाला|दूसरा वाला जोडो|dusra add karo)$/.test(
      text,
    )
  )
    return { action: "send", value: "Add option 2" };
  if (
    /^(add (the )?third( one)?|तीसरा जोडो|तीसरा वाला|तीसरा वाला जोडो|teesra add karo)$/.test(
      text,
    )
  )
    return { action: "send", value: "Add option 3" };
  if (
    /^(add (the )?first( one)?|पहला जोडो|पहला वाला|पहला वाला जोडो|pehla add karo)$/.test(
      text,
    )
  )
    return { action: "send", value: "Add option 1" };
  if (
    /^(review (my )?order|बस इतना|बस इतना ही|बस|हो गया|रिव्यू ऑर्डर|रिव्यू माय ऑर्डर|ऑर्डर रिव्यू करो|मेरा ऑर्डर रिव्यू करो|चेकआउट|bas itna|i’m done|i am done|i'm done|checkout)$/.test(
      text,
    )
  )
    return { action: "send", value: "review my order" };
  if (
    /^(what's in my cart|cart batao|कार्ट में क्या है|मेरे कार्ट में क्या है)$/.test(text)
  )
    return { action: "send", value: "view cart" };
  if (/^(remove (the )?last item|आखिरी हटाओ|last hatao)$/.test(text))
    return { action: "send", value: "remove last item" };
  if (
    /^(yes|yes please|confirm|haan|han|हाँ|हां|हा|जी हाँ|जी हां|यस|जी|add something else)$/.test(
      text,
    )
  )
    return stage === "shopping"
      ? { action: "send", value: "yes" }
      : { action: "check" };
  return { action: "send", value: raw };
}
