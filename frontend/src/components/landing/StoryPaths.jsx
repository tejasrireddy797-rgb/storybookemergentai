import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { BookOpen, Cross, Sparkles } from "lucide-react";
import Reveal from "./Reveal";

const christianStories = [
  {
    value: "Faith",
    hero: "Abraham",
    reference: "Genesis 12–22",
    title: "The Promise Under the Stars",
    sample: "Long ago, God asked Abraham to count the stars — and promised his family would outnumber them all…",
  },
  {
    value: "Courage",
    hero: "David",
    reference: "1 Samuel 17",
    title: "The Boy Who Faced the Giant",
    sample: "With five smooth stones and a heart full of courage, little David walked towards the giant nobody else dared to face…",
  },
  {
    value: "Wisdom",
    hero: "Solomon",
    reference: "1 Kings 3",
    title: "The Wisest Choice of All",
    sample: "When God offered young King Solomon anything in the world, he asked for something no one expected…",
  },
  {
    value: "Kindness",
    hero: "Ruth",
    reference: "The Book of Ruth",
    title: "Wherever You Go, I Will Go",
    sample: "Ruth could have gone home to an easier life — but her kind heart chose to stay, and it changed history…",
  },
  {
    value: "Forgiveness",
    hero: "Joseph",
    reference: "Genesis 37–45",
    title: "The Coat of Many Colours",
    sample: "Joseph's brothers were unkind to him — yet years later, standing in a palace, he chose to forgive them all…",
  },
];

const classicStories = [
  {
    value: "Courage",
    hero: "The Backyard Expedition",
    reference: "An original adventure",
    title: "Beyond the Garden Fence",
    sample: "Armed with a torch and a packed lunch, your little explorer sets off past the fence — where the wild things rustle…",
  },
  {
    value: "Kindness",
    hero: "The New Kid",
    reference: "An original adventure",
    title: "A Seat Saved at Lunch",
    sample: "Everyone stared at the new kid — everyone except one small hero with an extra sandwich…",
  },
  {
    value: "Curiosity",
    hero: "The Moonlight Library",
    reference: "An original adventure",
    title: "The Library That Opens at Midnight",
    sample: "At the stroke of twelve, the old library door creaks open — and tonight, your child holds the key…",
  },
  {
    value: "Honesty",
    hero: "The Broken Window",
    reference: "An original adventure",
    title: "The Truth About the Window",
    sample: "The ball sailed, the glass shattered — and one brave little voice said the hardest word of all: sorry…",
  },
  {
    value: "Friendship",
    hero: "The Treehouse Club",
    reference: "An original adventure",
    title: "Two Chairs in the Treehouse",
    sample: "The club had one rule: best friends only. So when your child built a second chair, everything changed…",
  },
];

const StoryPaths = () => {
  const [path, setPath] = useState("christian");
  const [selected, setSelected] = useState(0);
  const reduce = useReducedMotion();

  const stories = path === "christian" ? christianStories : classicStories;
  const story = stories[Math.min(selected, stories.length - 1)];

  const pickPath = (p) => {
    setPath(p);
    setSelected(0);
  };

  return (
    <section id="story-paths" className="mx-auto max-w-7xl px-6 py-24 lg:px-10 lg:py-32" data-testid="story-paths-section">
      <Reveal className="mx-auto max-w-2xl text-center">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">Two paths, one press</p>
        <h2 className="font-display mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
          Choose the stories your child <span className="italic text-[#3A5A40]">grows up on</span>
        </h2>
        <p className="mt-6 text-base leading-relaxed text-[#59646D] sm:text-lg">
          Pick a path and a value — we match it to a tale. Choose a Bible story and your child walks
          alongside its hero: faith with Abraham, courage with David, wisdom with Solomon.
        </p>
      </Reveal>

      <Reveal delay={0.1} className="mx-auto mt-12 flex max-w-xl gap-4">
        <button
          type="button"
          onClick={() => pickPath("christian")}
          data-testid="path-christian-button"
          aria-pressed={path === "christian"}
          className={`flex flex-1 items-center justify-center gap-3 rounded-2xl border px-6 py-5 text-sm font-bold transition-all duration-300 hover:-translate-y-1 ${
            path === "christian"
              ? "border-[#3A5A40] bg-[#3A5A40] text-[#FDFBF7] shadow-[0_12px_36px_rgba(58,90,64,0.3)]"
              : "border-[#2C363F]/15 bg-white text-[#2C363F] hover:border-[#3A5A40]/40"
          }`}
        >
          <Cross size={18} strokeWidth={1.5} aria-hidden="true" />
          Bible Stories
        </button>
        <button
          type="button"
          onClick={() => pickPath("classic")}
          data-testid="path-classic-button"
          aria-pressed={path === "classic"}
          className={`flex flex-1 items-center justify-center gap-3 rounded-2xl border px-6 py-5 text-sm font-bold transition-all duration-300 hover:-translate-y-1 ${
            path === "classic"
              ? "border-[#D97757] bg-[#D97757] text-[#FDFBF7] shadow-[0_12px_36px_rgba(217,119,87,0.3)]"
              : "border-[#2C363F]/15 bg-white text-[#2C363F] hover:border-[#D97757]/40"
          }`}
        >
          <Sparkles size={18} strokeWidth={1.5} aria-hidden="true" />
          Everyday Adventures
        </button>
      </Reveal>

      <Reveal delay={0.15} className="mt-8 flex flex-wrap justify-center gap-3">
        {stories.map((s, i) => (
          <button
            key={s.value}
            type="button"
            onClick={() => setSelected(i)}
            data-testid={`value-chip-${s.value.toLowerCase()}`}
            aria-pressed={selected === i}
            className={`rounded-full border px-6 py-2.5 text-sm font-semibold transition-all duration-300 hover:-translate-y-0.5 ${
              selected === i
                ? "border-[#2C363F] bg-[#2C363F] text-[#FDFBF7]"
                : "border-[#2C363F]/15 bg-white text-[#59646D] hover:border-[#2C363F]/40 hover:text-[#2C363F]"
            }`}
          >
            {s.value}
          </button>
        ))}
      </Reveal>

      <Reveal delay={0.2} className="mx-auto mt-12 max-w-3xl">
        <AnimatePresence mode="wait">
          <motion.article
            key={`${path}-${story.value}`}
            initial={{ opacity: 0, y: reduce ? 0 : 28 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: reduce ? 0 : -16 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden rounded-2xl border border-[#2C363F]/10 bg-white shadow-[0_16px_48px_rgba(44,54,63,0.08)]"
            data-testid="story-preview-card"
          >
            <div className={`px-8 py-3.5 text-xs font-bold uppercase tracking-[0.2em] ${path === "christian" ? "bg-[#3A5A40] text-[#FDFBF7]" : "bg-[#D97757] text-[#FDFBF7]"}`} data-testid="story-preview-path">
              {path === "christian" ? `Bible Story · ${story.reference}` : story.reference}
            </div>
            <div className="p-8 sm:p-10">
              <div className="flex items-center gap-3">
                <BookOpen size={20} strokeWidth={1.5} className="text-[#D97757]" aria-hidden="true" />
                <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#59646D]" data-testid="story-preview-value">
                  {story.value} · starring {story.hero}
                </p>
              </div>
              <h3 className="font-display mt-5 text-3xl font-semibold tracking-tight sm:text-4xl" data-testid="story-preview-title">
                {story.title}
              </h3>
              <p className="font-display mt-5 text-lg italic leading-relaxed text-[#59646D]" data-testid="story-preview-sample">
                “{story.sample}”
              </p>
              <p className="mt-6 text-sm font-semibold text-[#3A5A40]">
                …and your child's name, woven into every page.
              </p>
            </div>
          </motion.article>
        </AnimatePresence>
      </Reveal>
    </section>
  );
};

export default StoryPaths;
