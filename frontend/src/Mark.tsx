/** The languages Genie understands, each written the way its readers write it. */
export function Languages() {
  return (
    <>
      <b className="tongue">English</b>,{" "}
      <b className="tongue" lang="hi">
        हिन्दी
      </b>{" "}
      or <b className="tongue">Hinglish</b>
    </>
  );
}
/** Makes every price in a reply stand out. */
export function Prices({ text }: { text: string }) {
  return text
    .split(/(₹\d[\d,]*)/)
    .map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part));
}
