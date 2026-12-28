import { Volume2 } from "lucide-react";
import { useEffect, useState } from "react";
import { pickVoice } from "./speech";
import "./stall.css";
/* A small scene at a street stall. The menu has no samosas, and Genie says so. */
const asks = "Bhaiya, 200 के समोसे दे दो!";
/* Hindi voices say the word better from its own script. */
const asksAloud = asks.replace("Bhaiya", "भैया");
const answers = "समोसे तो नहीं हैं। पानी पुरी चलेगी?";
const speaks = "speechSynthesis" in window;
function say(text: string, pitch: number) {
  const line = new SpeechSynthesisUtterance(text);
  line.lang = "hi-IN";
  line.pitch = pitch;
  const voice = pickVoice(speechSynthesis.getVoices(), "hi-IN");
  if (voice) line.voice = voice;
  speechSynthesis.speak(line);
}
function Girl() {
  return (
    <g className="girl">
      <path
        d="M168 116C112 114 92 158 94 206C95 240 74 258 81 292C87 318 64 334 75 368C82 390 104 392 118 384L220 384C236 392 258 386 262 364C267 336 248 318 254 292C260 262 240 240 242 206C244 156 222 116 168 116Z"
        fill="#3a1c22"
      />
      <path
        d="M58 424C60 366 84 340 142 324L194 324C250 340 270 366 272 424Z"
        fill="#4a76a8"
      />
      <path d="M152 274V322Q168 346 184 322V274Z" fill="#d08f63" />
      <path d="M146 320L128 424H208L190 320Q168 356 146 320Z" fill="#fff" />
      <text
        x="168"
        y="398"
        textAnchor="middle"
        fontSize="21"
        fontWeight="800"
        fill="#a01b54"
        stroke="none"
      >
        DILLI
      </text>
      <path
        d="M146 318L112 336L108 358L126 362L132 424M190 318L224 336L228 358L210 362L204 424"
        fill="#7ba3cf"
      />
      <path
        d="M84 392h26v18h-26zM226 392h26v18h-26z"
        stroke="#ffc642"
        strokeWidth={2}
      />
      <path
        d="M115 205C115 256 142 293 168 294C194 293 221 256 221 205C221 165 200 146 168 146C136 146 115 165 115 205Z"
        fill="#e3a578"
      />
      <path
        className="lock"
        d="M112 196C88 234 108 262 94 294C84 320 100 338 88 372C112 360 122 334 114 312C106 290 126 262 112 196Z"
        fill="#5a2c2e"
      />
      <path
        className="lock"
        d="M224 196C248 234 228 262 242 294C252 320 236 338 248 372C224 360 214 334 222 312C230 290 210 262 224 196Z"
        fill="#5a2c2e"
      />
      <path
        d="M190 142C172 178 132 184 115 236C92 200 98 120 168 118C240 118 244 200 221 236C218 196 206 170 190 142Z"
        fill="#3a1c22"
      />
      <path
        d="M118 188Q134 166 158 154M226 190Q222 170 212 158"
        stroke="#9a5a44"
        strokeWidth={3}
      />
      <g transform="rotate(-4 168 142)">
        <path
          d="M118 128h44q4 26 -20 27q-22 -1 -24 -27zM174 128h44q-2 26 -24 27q-24 -1 -20 -27zM162 134h12"
          fill="#a01b54"
        />
        <path d="M128 136l8 10M184 136l8 10" stroke="#fff" strokeWidth={3} />
      </g>
      <g fill="#dfe3ea" strokeWidth={2.5}>
        <path className="jhumka" d="M114 240v8q-9 2 -10 14h20q-1 -12 -10 -14" />
        <path className="jhumka" d="M222 240v8q-9 2 -10 14h20q-1 -12 -10 -14" />
      </g>
      <path d="M132 203q10 -7 21 -2M184 201q11 -5 21 2" strokeWidth={5} />
      <g className="girlEyes">
        <ellipse cx="144" cy="224" rx="9" ry="10" fill="#fff" strokeWidth={2} />
        <ellipse cx="194" cy="224" rx="9" ry="10" fill="#fff" strokeWidth={2} />
        <g fill="#3a1c22" stroke="none">
          <circle cx="146" cy="225" r="7.5" />
          <circle cx="196" cy="225" r="7.5" />
        </g>
        <g fill="#fff" stroke="none">
          <circle cx="148" cy="222" r="2.500" />
          <circle cx="198" cy="222" r="2.500" />
        </g>
        <path d="M128 217Q143 209 154 219M210 217Q195 209 184 219" />
      </g>
      <g fill="#e0588a" opacity=".45" stroke="none">
        <ellipse cx="131" cy="246" rx="9" ry="6" />
        <ellipse cx="207" cy="246" rx="9" ry="6" />
      </g>
      <path d="M166 243q4 4 7 0" strokeWidth={3} />
      <circle cx="175" cy="241" r="2" fill="#fff" strokeWidth={1.5} />
      <path
        className="smiling"
        d="M152 261Q169 267 186 261Q170 282 152 261Z"
        fill="#c2185b"
        strokeWidth={3}
      />
      <path
        className="talking"
        d="M154 260Q169 254 184 260Q182 280 169 280Q156 280 154 260Z"
        fill="#7a1238"
        stroke="#c2185b"
      />
      <g className="arm">
        <g transform="rotate(7 318 300)">
          <rect x="294" y="240" width="50" height="86" rx="9" fill="#2b1220" />
          <rect
            x="299"
            y="248"
            width="40"
            height="66"
            rx="4"
            fill="#fff"
            stroke="none"
          />
          <text
            x="319"
            y="274"
            textAnchor="middle"
            fontSize="17"
            fontWeight="800"
            fill="#a01b54"
            stroke="none"
          >
            ₹200
          </text>
        </g>
        <path
          d="M240 350Q272 388 302 338L324 350Q302 430 238 406Z"
          fill="#4a76a8"
        />
        <path d="M296 334l32 18l-7 13l-32 -18z" fill="#7ba3cf" />
        <path
          d="M302 334Q290 306 304 298Q318 296 336 304Q346 326 326 346Z"
          fill="#e3a578"
        />
        <path d="M316 310q10 -3 20 2M316 320q10 -2 19 3" strokeWidth={3} />
      </g>
    </g>
  );
}
function Bhaiya() {
  return (
    <g transform="translate(352 262) scale(1.75)">
      <g className="bhaiya">
        <use className="steam" href="/genie.svg#steam" />
        <g stroke="#2b1220">
          <use href="/genie.svg#bowl" />
          <use href="/genie.svg#cheeks" />
          <use className="blink" href="/genie.svg#eyes" />
          <ellipse
            className="replying"
            cx="52"
            cy="72"
            rx="6"
            ry="4"
            fill="#7a1238"
            strokeWidth={2}
          />
          <path
            className="moustache"
            d="M52 63Q46 60 42 65Q38 69 33 64Q36 75 45 71Q50 70 52 66Q54 70 59 71Q68 75 71 64Q66 69 62 65Q58 60 52 63Z"
            fill="#2b1220"
            strokeWidth={1}
          />
        </g>
      </g>
    </g>
  );
}
export function Stall({ order }: { order: () => void }) {
  const [take, setTake] = useState(0);
  useEffect(() => () => window.speechSynthesis?.cancel(), []);
  return (
    <div className="samosaStall">
      <div className="samosaScene" key={take}>
        <div className="bubbles">
          <p className="says asks">
            <span lang="hi">{asks}</span>
            <small>₹200 worth of samosas, please!</small>
          </p>
          <p className="says answers">
            <span lang="hi">{answers}</span>
            <small>No samosas. Pani puri instead?</small>
          </p>
        </div>
        <svg
          viewBox="30 100 530 400"
          fill="none"
          stroke="#2b1220"
          strokeWidth={4}
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <Girl />
          <Bhaiya />
          <g className="puris">
            <ellipse cx="318" cy="416" rx="54" ry="11" fill="#fff" />
            {[
              [290, 400],
              [318, 402],
              [346, 400],
              [304, 384],
              [332, 384],
            ].map(([x, y]) => (
              <g key={x}>
                <circle cx={x} cy={y} r="14" fill="#f0a63c" strokeWidth={3} />
                <ellipse
                  cx={x}
                  cy={y - 6}
                  rx="7"
                  ry="4"
                  fill="#7a4a1c"
                  strokeWidth={2}
                />
              </g>
            ))}
          </g>
          <rect x="40" y="422" width="510" height="20" rx="8" fill="#fff" />
          <path d="M54 442H536V498H54Z" fill="#541437" />
          <path
            d="M54 442h482v14a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0a24 22 0 0 1-48.200 0z"
            fill="#e0588a"
          />
        </svg>
      </div>
      <div className="samosaActions">
        <button onClick={order}>
          <span lang="hi">हाँ, चलेगी!</span> Show me
        </button>
        {speaks && (
          <button
            onClick={() => {
              speechSynthesis.cancel();
              setTake(take + 1);
              say(asksAloud, 1.3);
              say(answers, 0.8);
            }}
          >
            <Volume2 size={18} /> Hear them
          </button>
        )}
      </div>
    </div>
  );
}
