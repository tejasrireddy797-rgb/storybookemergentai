import { useEffect } from "react";
import Lenis from "lenis";
import "@/App.css";
import Nav from "@/components/landing/Nav";
import Hero from "@/components/landing/Hero";
import Marquee from "@/components/landing/Marquee";
import HowItWorks from "@/components/landing/HowItWorks";
import StoryPaths from "@/components/landing/StoryPaths";
import Showcase from "@/components/landing/Showcase";
import Hardware from "@/components/landing/Hardware";
import Testimonials from "@/components/landing/Testimonials";
import Footer from "@/components/landing/Footer";

function App() {
  useEffect(() => {
    const lenis = new Lenis({ lerp: 0.09, smoothWheel: true });
    let rafId;
    const loop = (time) => {
      lenis.raf(time);
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(rafId);
      lenis.destroy();
    };
  }, []);

  return (
    <div className="relative min-h-screen bg-[#FDFBF7] text-[#2C363F]" data-testid="landing-page">
      <div className="noise-overlay" aria-hidden="true" />
      <Nav />
      <main>
        <Hero />
        <Marquee />
        <HowItWorks />
        <StoryPaths />
        <Showcase />
        <Hardware />
        <Testimonials />
      </main>
      <Footer />
    </div>
  );
}

export default App;
