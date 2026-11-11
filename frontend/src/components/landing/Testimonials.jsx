import { Quote } from "lucide-react";
import Reveal from "./Reveal";

const quotes = [
  {
    text: "My daughter asked for 'the dragon book about me' three nights in a row. We printed a sequel on night four.",
    name: "Priya M.",
    role: "Mother of a 6-year-old heroine",
  },
  {
    text: "The Pi press sits on our bookshelf and just works. It feels like having a tiny bookbindery at home.",
    name: "Daniel K.",
    role: "Father of two, tinkerer",
  },
  {
    text: "Bedtime used to be a negotiation. Now it's the part of the day everyone races towards.",
    name: "Sofia R.",
    role: "Mother of a reluctant reader",
  },
];

const Testimonials = () => (
  <section id="praise" className="border-t border-[#2C363F]/10 bg-[#F4F0E6]/60 py-24 lg:py-32" data-testid="testimonials-section">
    <div className="mx-auto max-w-7xl px-6 lg:px-10">
      <Reveal>
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">Praise</p>
        <h2 className="font-display mt-4 max-w-xl text-4xl font-semibold tracking-tight sm:text-5xl">
          Loved at bedtimes everywhere
        </h2>
      </Reveal>
      <div className="mt-16 grid gap-6 md:grid-cols-3">
        {quotes.map((q, i) => (
          <Reveal key={q.name} delay={0.1 + i * 0.08} data-testid={`testimonial-card-${i}`}>
            <figure className="flex h-full flex-col rounded-xl border border-[#2C363F]/10 bg-white p-8 transition-all duration-300 hover:-translate-y-1 hover:shadow-[0_16px_48px_rgba(44,54,63,0.08)]">
              <Quote size={22} strokeWidth={1.5} className="text-[#D97757]" aria-hidden="true" />
              <blockquote className="font-display mt-5 flex-1 text-lg italic leading-relaxed text-[#2C363F]">
                “{q.text}”
              </blockquote>
              <figcaption className="mt-6 border-t border-[#2C363F]/10 pt-4">
                <p className="text-sm font-bold">{q.name}</p>
                <p className="text-xs font-semibold text-[#59646D]">{q.role}</p>
              </figcaption>
            </figure>
          </Reveal>
        ))}
      </div>
    </div>
  </section>
);

export default Testimonials;
