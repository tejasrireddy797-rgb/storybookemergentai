import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { Sparkles } from "lucide-react";

const HERO_IMG =
  "https://images.unsplash.com/photo-1599689868384-59cb2b01bb21?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2OTF8MHwxfHNlYXJjaHwxfHxjaGlsZCUyMHJlYWRpbmclMjBib29rJTIwd2FybSUyMGxpZ2h0fGVufDB8fHx8MTc5NDQxMjg1NXww&ixlib=rb-4.1.0&q=85";

const lines = [
  { text: "Every bedtime,", accent: false },
  { text: "a brand-new", accent: false },
  { text: "adventure —", accent: true },
  { text: "printed at home.", accent: false },
];

const Hero = () => {
  const reduce = useReducedMotion();
  const imgRef = useRef(null);
  const { scrollYProgress } = useScroll({ target: imgRef, offset: ["start start", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], [0, reduce ? 0 : 70]);

  return (
    <section id="top" className="mx-auto grid max-w-7xl items-center gap-14 px-6 pb-20 pt-32 lg:grid-cols-[1.05fr_0.95fr] lg:px-10 lg:pt-40" data-testid="hero-section">
      <div>
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.15 }}
          className="mb-8 inline-flex items-center gap-2 rounded-full border border-[#D97757]/30 bg-[#D97757]/10 px-4 py-1.5"
          data-testid="hero-badge"
        >
          <Sparkles size={14} strokeWidth={1.5} className="text-[#D97757]" aria-hidden="true" />
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">AI tales, real pages</span>
        </motion.div>

        <h1 className="font-display text-5xl font-semibold leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl" data-testid="hero-headline">
          {lines.map((line, i) => (
            <span key={i} className="block overflow-hidden pb-1">
              <motion.span
                className={`block ${line.accent ? "italic text-[#D97757]" : ""}`}
                initial={{ y: reduce ? 0 : "110%" }}
                animate={{ y: 0 }}
                transition={{ type: "spring", stiffness: 70, damping: 16, delay: reduce ? 0 : 0.25 + i * 0.13 }}
              >
                {line.text}
              </motion.span>
            </span>
          ))}
        </h1>

        <motion.p
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: reduce ? 0 : 0.9 }}
          className="mt-8 max-w-md text-base leading-relaxed text-[#59646D] sm:text-lg"
          data-testid="hero-subcopy"
        >
          FablePress writes and illustrates a one-of-a-kind storybook starring your child — everyday adventures
          or Bible stories built on the values you choose, like faith with Abraham — then prints it right in
          your living room on a tiny Raspberry&nbsp;Pi-powered press.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: reduce ? 0 : 1.05 }}
          className="mt-10 flex flex-wrap items-center gap-4"
        >
          <a
            href="#waitlist"
            data-testid="hero-cta-button"
            className="rounded-full bg-[#3A5A40] px-8 py-3.5 text-sm font-semibold text-[#FDFBF7] shadow-[0_10px_32px_rgba(58,90,64,0.3)] transition-all duration-300 hover:-translate-y-1 hover:bg-[#2C4A32] hover:shadow-[0_16px_40px_rgba(58,90,64,0.35)]"
          >
            Start their story
          </a>
          <a
            href="#how-it-works"
            data-testid="hero-secondary-button"
            className="rounded-full border border-[#2C363F]/25 px-8 py-3.5 text-sm font-semibold text-[#2C363F] transition-all duration-300 hover:-translate-y-1 hover:bg-[#2C363F] hover:text-[#FDFBF7]"
          >
            See how it works
          </a>
        </motion.div>
      </div>

      <motion.div
        ref={imgRef}
        initial={{ opacity: 0, scale: 0.96 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.9, delay: reduce ? 0 : 0.5 }}
        className="relative"
        data-testid="hero-image-wrap"
      >
        <div className="absolute -inset-6 -z-10 rounded-[2.5rem] bg-[#3A5A40]/10" aria-hidden="true" />
        <div className="overflow-hidden rounded-2xl shadow-[0_24px_64px_rgba(44,54,63,0.18)]">
          <motion.img
            src={HERO_IMG}
            alt="A child reading a storybook in warm light"
            style={{ y }}
            className="h-[420px] w-full scale-110 object-cover sm:h-[520px]"
            data-testid="hero-image"
          />
        </div>
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: reduce ? 0 : 1.2 }}
          className="absolute -bottom-6 -left-4 rounded-xl border border-white/60 bg-[#FDFBF7]/85 px-5 py-4 shadow-[0_12px_40px_rgba(44,54,63,0.12)] backdrop-blur-xl sm:-left-10"
          data-testid="hero-floating-card"
        >
          <p className="font-display text-2xl font-semibold text-[#3A5A40]">4 min</p>
          <p className="text-xs font-semibold uppercase tracking-[0.15em] text-[#59646D]">from idea to printed book</p>
        </motion.div>
      </motion.div>
    </section>
  );
};

export default Hero;
