import { PenLine, Wand2, Printer } from "lucide-react";
import Reveal from "./Reveal";

const SHOWCASE_IMG =
  "https://images.unsplash.com/photo-1512331455279-c8ae8178f586?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA1OTN8MHwxfHNlYXJjaHwyfHxvcGVuJTIwZmFpcnklMjB0YWxlJTIwYm9va3xlbnwwfHx8fDE3OTQ0MTI4NTV8MA&ixlib=rb-4.1.0&q=85";

const steps = [
  {
    icon: PenLine,
    num: "01",
    title: "Tell us about your little hero",
    body: "Their name, age, favourite things and the lesson or adventure you want tonight's tale to carry.",
  },
  {
    icon: Wand2,
    num: "02",
    title: "AI writes & illustrates the tale",
    body: "A completely original story is written and illustrated around your child — never the same book twice.",
  },
  {
    icon: Printer,
    num: "03",
    title: "Your press prints it at home",
    body: "The FablePress unit, powered by Raspberry Pi, prints and binds the book on your desk in minutes.",
  },
];

const HowItWorks = () => (
  <section id="how-it-works" className="mx-auto max-w-7xl px-6 py-24 lg:px-10 lg:py-32" data-testid="how-it-works-section">
    <Reveal>
      <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">How it works</p>
      <h2 className="font-display mt-4 max-w-2xl text-4xl font-semibold tracking-tight sm:text-5xl">
        From spark to storybook in three small steps
      </h2>
    </Reveal>

    <div className="mt-16 grid gap-6 md:grid-cols-3">
      <Reveal delay={0.1} className="group relative overflow-hidden rounded-xl border border-[#2C363F]/10 bg-white md:row-span-2" data-testid="how-it-works-image-card">
        <img
          src={SHOWCASE_IMG}
          alt="An open fairy tale book glowing with magical light"
          className="h-full min-h-[320px] w-full object-cover transition-transform duration-700 group-hover:scale-105"
          data-testid="how-it-works-image"
        />
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#2C363F]/80 to-transparent p-6">
          <p className="font-display text-xl italic text-[#FDFBF7]">No two books are ever alike.</p>
        </div>
      </Reveal>

      {steps.map((s, i) => (
        <Reveal key={s.num} delay={0.15 + i * 0.1} className={i === 2 ? "md:col-start-3 md:row-start-1" : ""} data-testid={`step-card-${s.num}`}>
          <div className="h-full rounded-xl border border-[#2C363F]/10 bg-white p-8 transition-all duration-300 hover:-translate-y-1 hover:shadow-[0_16px_48px_rgba(44,54,63,0.08)]">
            <div className="flex items-center justify-between">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-[#3A5A40]/10 text-[#3A5A40]">
                <s.icon size={20} strokeWidth={1.5} aria-hidden="true" />
              </span>
              <span className="font-display text-sm italic text-[#59646D]">{s.num}</span>
            </div>
            <h3 className="font-display mt-6 text-2xl font-semibold">{s.title}</h3>
            <p className="mt-3 text-sm leading-relaxed text-[#59646D]">{s.body}</p>
          </div>
        </Reveal>
      ))}
    </div>
  </section>
);

export default HowItWorks;
