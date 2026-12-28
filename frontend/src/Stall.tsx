import { Volume2 } from "lucide-react";
import { useEffect, useState } from "react";
import { pickVoice } from "./speech";
import "./stall.css";
/* A small scene at a street stall. The menu has no samosas, and Genie says so. */
const asks = "भैया, दो सौ के समोसे दे दो!";
const answers = "दीदी, समोसे तो नहीं हैं। चटपटी पानी पुरी चलेगी?";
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
        className="braid"
        d="M92 240Q58 262 70 300Q52 318 66 346Q52 366 68 392L88 392Q100 366 88 346Q104 318 92 300Q110 276 112 250Z"
        fill="#43202f"
      />
      <path d="M72 300q10 8 20 0M68 346q10 8 20 0" stroke="#8a5068" />
      <path d="M66 392q12 10 24 0l4 20q-16 8 -32 0z" fill="#e8882a" />
      <path
        d="M96 230Q84 122 168 118Q254 122 242 230Q240 262 226 276L112 276Q98 262 96 230Z"
        fill="#43202f"
      />
      <path
        d="M66 424Q66 340 128 318L208 318Q268 340 270 424Z"
        fill="#a01b54"
      />
      <path d="M148 280L148 316Q168 340 190 316L190 280Z" fill="#c98556" />
      <path d="M140 316Q168 350 198 316" stroke="#ffc642" strokeWidth={6} />
      <path
        d="M122 320Q150 372 236 424L186 424Q118 388 104 328Z"
        fill="#fff3d6"
      />
      <path d="M124 350Q152 392 196 422" stroke="#e8882a" strokeWidth={3} />
      <circle cx="106" cy="226" r="11" fill="#dc9b6c" />
      <circle cx="232" cy="226" r="11" fill="#dc9b6c" />
      <path
        d="M108 208Q104 292 168 298Q234 292 230 208Q228 146 168 146Q110 146 108 208Z"
        fill="#dc9b6c"
      />
      <path
        d="M168 142Q122 144 104 224Q118 206 126 186Q154 180 170 152Q184 180 212 186Q220 206 234 224Q216 144 168 142Z"
        fill="#43202f"
      />
      <g fill="#ffc642" strokeWidth={3}>
        <path className="jhumka" d="M105 238l-9 16h18z" />
        <path className="jhumka" d="M233 238l-9 16h18z" />
      </g>
      <circle cx="169" cy="194" r="4.5" fill="#a01b54" stroke="none" />
      <path d="M130 202q10 -9 21 -3M187 199q11 -6 21 3" />
      <g className="girlEyes" fill="#2b1220" stroke="none">
        <ellipse cx="141" cy="225" rx="8" ry="11" />
        <ellipse cx="197" cy="225" rx="8" ry="11" />
        <circle cx="144" cy="221" r="3" fill="#fff" />
        <circle cx="200" cy="221" r="3" fill="#fff" />
      </g>
      <g fill="#e0588a" opacity=".5" stroke="none">
        <ellipse cx="125" cy="250" rx="11" ry="7" />
        <ellipse cx="213" cy="250" rx="11" ry="7" />
      </g>
      <path d="M167 238q4 5 7 0" strokeWidth={3} />
      <path className="smiling" d="M152 260q17 17 34 0" />
      <path
        className="talking"
        d="M154 258Q169 252 184 258Q182 280 169 280Q156 280 154 258Z"
        fill="#7a1238"
      />
      <g className="arm">
        <g className="notes" strokeWidth={3}>
          {[-26, 6].map((turn) => (
            <g key={turn} transform={`rotate(${turn} 320 332)`}>
              <rect
                x="302"
                y="262"
                width="36"
                height="58"
                rx="4"
                fill="#c9b6e4"
              />
              <text
                x="320"
                y="288"
                transform="rotate(-90 320 288)"
                textAnchor="middle"
                dominantBaseline="central"
                fontSize="17"
                fontWeight="800"
                fill="#43202f"
                stroke="none"
              >
                ₹100
              </text>
            </g>
          ))}
        </g>
        <path
          d="M236 346Q272 392 306 332L326 344Q300 432 234 404Z"
          fill="#a01b54"
        />
        <path d="M303 336l22 13" stroke="#ffc642" strokeWidth={6} />
        <path
          d="M304 330Q296 306 312 304Q332 298 338 314Q342 332 326 342Z"
          fill="#dc9b6c"
        />
        <path d="M318 316q10 -4 18 0M319 325q9 -3 17 1" strokeWidth={3} />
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
            <small>Bhaiya, ₹200 worth of samosas, please!</small>
          </p>
          <p className="says answers">
            <span lang="hi">{answers}</span>
            <small>No samosas, didi. How about tangy pani puri?</small>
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
              say(asks, 1.35);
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
