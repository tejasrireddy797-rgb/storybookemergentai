import { BookOpen, Palette, Heart } from "lucide-react";
import Reveal from "./Reveal";

const IMG =
  "https://images.unsplash.com/photo-1512331455279-c8ae8178f586?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA1OTN8MHwxfHNlYXJjaHwyfHxvcGVuJTIwZmFpcnklMjB0YWxlJTIwYm9va3xlbnwwfHx8fDE3OTQ0MTI4NTV8MA&ixlib=rb-4.1.0&q=85";

const features = [
  { icon: BookOpen, title: "Stories that star them", body: "Their name, street, pet and best friend woven straight into the plot." },
  { icon: Palette, title: "Illustrated on the fly", body: "Every page gets original artwork in a warm, storybook illustration style." },
  { icon: Heart, title: "Keepsakes, not screens", body: "A real printed book they'll pull off the shelf for years to come." },
];

const Showcase = () => (
  <section id="storybooks" className="border-y border-[#2C363F]/10 bg-[#F4F0E6]/60 py-24 lg:py-32" data-testid="showcase-section">
    <div className="mx-auto grid max-w-7xl items-center gap-16 px-6 lg:grid-cols-2 lg:px-10">
      <Reveal className="relative order-2 lg:order-1" data-testid="showcase-image-wrap">
        <div className="absolute -inset-5 -z-10 rounded-[2rem] border border-[#D97757]/25" aria-hidden="true" />
        <div className="group overflow-hidden rounded-2xl shadow-[0_20px_56px_rgba(44,54,63,0.15)]">
          <img
            src={IMG}
            alt="An open storybook surrounded by magical lights"
            className="h-[380px] w-full object-cover transition-transform duration-700 group-hover:scale-105 sm:h-[460px]"
            data-testid="showcase-image"
          />
        </div>
      </Reveal>

      <div className="order-1 lg:order-2">
        <Reveal>
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">The storybooks</p>
          <h2 className="font-display mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
            A library where every book is <span className="italic text-[#3A5A40]">theirs</span>
          </h2>
        </Reveal>
        <div className="mt-12 space-y-8">
          {features.map((f, i) => (
            <Reveal key={f.title} delay={0.1 + i * 0.08} data-testid={`showcase-feature-${i}`}>
              <div className="flex gap-5">
                <span className="mt-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#D97757]/12 text-[#D97757]">
                  <f.icon size={18} strokeWidth={1.5} aria-hidden="true" />
                </span>
                <div>
                  <h3 className="font-display text-xl font-semibold">{f.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-[#59646D]">{f.body}</p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </div>
  </section>
);

export default Showcase;
