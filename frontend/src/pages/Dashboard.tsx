import { useState } from "react";
import { Link } from "react-router-dom";
import NewEditionModal from "../components/NewEditionModal";

const STEPS = [
  { title: "Upload", text: "Press New edition and drop in your PDF." },
  { title: "Plan", text: "Open Plan posts, pick platforms and approve the ideas." },
  { title: "Publish", text: "Check each post, set a date and follow it in the Posting calendar." },
];

// Where the three post cards sit at each step: inside the page, fanned out, lined up on dates.
const CARDS = [
  ["translate(20px,40px) scale(.5)", "translate(30px,90px) scale(.5)", "translate(40px,140px) scale(.5)"],
  ["translate(190px,0) rotate(-6deg)", "translate(250px,100px) rotate(4deg)", "translate(180px,190px) rotate(-3deg)"],
  ["translate(240px,10px)", "translate(240px,110px)", "translate(240px,210px)"],
];

/** A drawing of the tool: one magazine page turning into scheduled posts. */
function Preview({ step }: { step: number }) {
  return (
    <div aria-hidden="true" className="relative mx-auto h-[19rem] w-[22rem] max-w-full">
      <div className="absolute left-0 top-0 flex h-72 w-52 flex-col gap-2 bg-white p-4 shadow-[0_24px_40px_-16px_#2E100066]">
        <b className="border-b-4 border-accent-500 pb-1 font-display text-2xl">Magazine</b>
        <span className="h-24 bg-accent-100" />
        {[100, 90, 95, 70, 85].map((w, i) => <span key={i} className="h-2 bg-ink-100" style={{ width: `${w}%` }} />)}
      </div>
      {["Instagram", "LinkedIn", "X"].map((name, i) => (
        <div key={name} className="absolute left-0 top-0 flex h-20 w-28 flex-col justify-between bg-accent-500 p-2 text-white shadow-lg transition-all duration-700" style={{ transform: CARDS[step][i], opacity: step ? 1 : 0, transitionDelay: `${i * 90}ms` }}>
          <b className="text-sm">{name}</b>
          <span className="text-xs">{step === 2 ? `Day ${i * 2 + 1}, 10:00` : "Post idea"}</span>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [step, setStep] = useState(1);
  const [creating, setCreating] = useState(false);
  return (
    <div className="relative flex min-h-[calc(100vh-4rem)] flex-col justify-center overflow-hidden bg-accent-50 px-5 py-8">
      <span aria-hidden="true" className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-accent-100" />
      <div className="relative mx-auto grid w-full max-w-5xl items-center gap-10 md:grid-cols-2">
        <div>
          <h1 className="font-display text-5xl md:text-6xl">One magazine in, a week of posts out.</h1>
          <div className="mt-6 flex flex-wrap gap-3">
            <button className="btn-primary" onClick={() => setCreating(true)}>New edition</button>
            <Link to="/editions" className="btn-secondary">My editions</Link>
          </div>
        </div>
        <Preview step={step} />
      </div>
      <ol className="relative mx-auto mt-8 grid w-full max-w-5xl gap-2 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.title}>
            <button aria-pressed={step === i} onClick={() => setStep(i)} onPointerEnter={() => setStep(i)} onFocus={() => setStep(i)} className={`h-full w-full border-t-4 p-4 text-left transition-colors ${step === i ? "border-accent-500 bg-white" : "border-accent-100"}`}>
              <b className="block font-display text-2xl">{i + 1}. {s.title}</b>
              <span className="mt-1 block text-sm">{s.text}</span>
            </button>
          </li>
        ))}
      </ol>
      {creating && <NewEditionModal onClose={() => setCreating(false)} />}
    </div>
  );
}
