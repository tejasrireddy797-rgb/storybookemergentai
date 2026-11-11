import { Wifi, VolumeX, Zap } from "lucide-react";
import Reveal from "./Reveal";

const DESK_IMG =
  "https://images.unsplash.com/photo-1601642964568-1917224f4e4d?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODF8MHwxfHNlYXJjaHwyfHxtaW5pbWFsaXN0JTIwZGVzayUyMGRldmljZSUyMHdhcm0lMjBsaWdodHxlbnwwfHx8fDE3OTQ0MTI4NTV8MA&ixlib=rb-4.1.0&q=85";

const specs = [
  { icon: Wifi, label: "Wi-Fi connected", testId: "spec-wifi" },
  { icon: VolumeX, label: "Whisper-quiet printing", testId: "spec-quiet" },
  { icon: Zap, label: "Always ready by the bed", testId: "spec-ready" },
];

const Hardware = () => (
  <section id="the-press" className="mx-auto max-w-7xl px-6 py-24 lg:px-10 lg:py-32" data-testid="hardware-section">
    <Reveal className="mx-auto max-w-3xl text-center">
      <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">The Press</p>
      <h2 className="font-display mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
        A tiny printing press, powered by <span className="italic text-[#3A5A40]">Raspberry&nbsp;Pi</span>
      </h2>
      <p className="mt-6 text-base leading-relaxed text-[#59646D] sm:text-lg">
        No ink cartridges the size of a shoebox. No office monstrosity. Just a quiet little press on the shelf
        that turns tonight's idea into tomorrow's favourite book.
      </p>
    </Reveal>

    <Reveal delay={0.15} className="mt-16" data-testid="hardware-image-wrap">
      <div className="group overflow-hidden rounded-2xl shadow-[0_28px_72px_rgba(44,54,63,0.18)]">
        <img
          src={DESK_IMG}
          alt="A warm, minimal desk with the home printing station"
          className="h-[320px] w-full object-cover transition-transform duration-700 group-hover:scale-105 sm:h-[480px]"
          data-testid="hardware-image"
        />
      </div>
    </Reveal>

    <div className="mx-auto mt-14 grid max-w-4xl gap-6 sm:grid-cols-3">
      {specs.map((s, i) => (
        <Reveal key={s.label} delay={0.1 + i * 0.08} data-testid={s.testId}>
          <div className="flex items-center gap-4 rounded-xl border border-[#2C363F]/10 bg-white px-6 py-5 transition-all duration-300 hover:-translate-y-1 hover:shadow-[0_12px_36px_rgba(44,54,63,0.08)]">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#3A5A40]/10 text-[#3A5A40]">
              <s.icon size={18} strokeWidth={1.5} aria-hidden="true" />
            </span>
            <p className="text-sm font-semibold">{s.label}</p>
          </div>
        </Reveal>
      ))}
    </div>
  </section>
);

export default Hardware;
