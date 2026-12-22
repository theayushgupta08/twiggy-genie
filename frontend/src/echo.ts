// Ignore recognizable playback picked up by the microphone. Do not strip
// words and execute the remainder, which could change the user's intent.
function words(text: string) {
  return text.toLocaleLowerCase().match(/[\p{L}\p{N}\p{M}]+/gu) ?? [];
}
export function overlapsReply(transcript: string, reply: string) {
  if (!reply) return false;
  const heard = words(transcript);
  const source = " " + words(reply).join(" ") + " ";
  if (!heard.length) return true;
  if (source.includes(" " + heard.join(" ") + " ")) return true;
  for (let i = 0; i + 3 <= heard.length; i++) {
    if (source.includes(" " + heard.slice(i, i + 3).join(" ") + " "))
      return true;
  }
  return false;
}

/** Words the app asks people to say, so hearing them is never proof of an echo. */
const invited =
  /^(please )?(add it|order it|(add |the |choose )*(option |number )?(one|two|three|1|2|3|first|second|third)( one)?|switch( restaurants?)?|keep( them| it| my order)?|review (my )?order|show me the menu)( please)?$/;

/**
 * Decide whether a finished transcript is only Genie's own voice.
 * Consent stages use the strict rule: a doubtful "yes" is asked again.
 */
export function heardItself(
  transcript: string,
  reply: string,
  strict: boolean,
  names: string[] = [],
) {
  if (!overlapsReply(transcript, reply)) return false;
  if (strict) return true;
  const said = words(transcript).join(" ");
  if (invited.test(said)) return false;
  // Someone repeating a dish name they just heard is choosing it.
  const request =
    /^(please |can you |could you |i want |i will have |i ll have |give me |get me |mujhe )*(add |order |get |choose |take )?(the )?/;
  const rest = said.replace(request, "");
  return !names.some((name) => {
    const dish = words(name).join(" ");
    return rest && (dish === rest || dish.startsWith(rest + " "));
  });
}

/** While Genie is speaking: is this partial transcript a person, not playback? */
export function someoneElse(partial: string, reply: string) {
  const heard = words(partial);
  if (!heard.length) return false;
  const source = words(reply);
  const known = heard.filter((word, i) =>
    source.some(
      (s) => s === word || (i === heard.length - 1 && s.startsWith(word)),
    ),
  ).length;
  return known / heard.length < 0.5;
}
