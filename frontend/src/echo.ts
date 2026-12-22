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
