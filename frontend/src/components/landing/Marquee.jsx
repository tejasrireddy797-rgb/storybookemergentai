import Marquee from "react-fast-marquee";
import { Asterisk } from "lucide-react";

const words = ["Personalized", "Bible-Inspired", "Magical", "AI-Crafted", "Raspberry Pi Powered", "Heirloom Quality"];

const EditorialMarquee = () => (
  <section className="border-y border-[#2C363F]/10 bg-[#F4F0E6] py-7" data-testid="editorial-marquee" aria-hidden="true">
    <Marquee speed={28} gradient={false} pauseOnHover>
      {words.map((w) => (
        <span key={w} className="mx-10 flex items-center gap-20">
          <span className="font-display text-2xl italic text-[#2C363F]/80 sm:text-3xl">{w}</span>
          <Asterisk size={22} strokeWidth={1.5} className="text-[#D97757]" />
        </span>
      ))}
    </Marquee>
  </section>
);

export default EditorialMarquee;
