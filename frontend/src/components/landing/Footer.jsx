import { useState } from "react";
import axios from "axios";
import { ArrowRight, Check } from "lucide-react";
import Logo from "./Logo";
import Reveal from "./Reveal";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Footer = () => {
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState("idle");

  const submit = async (e) => {
    e.preventDefault();
    if (!email) return;
    setStatus("sending");
    try {
      await axios.post(`${API}/waitlist`, { email });
      setStatus("done");
    } catch {
      setStatus("error");
    }
  };

  return (
    <footer id="waitlist" className="bg-[#2C363F] text-[#FDFBF7]" data-testid="site-footer">
      <div className="mx-auto max-w-7xl px-6 py-24 lg:px-10 lg:py-32">
        <Reveal>
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D97757]">Join the waitlist</p>
          <h2 className="font-display mt-6 text-[11vw] font-semibold leading-[0.95] tracking-tight sm:text-[8vw]" data-testid="footer-cta-headline">
            Start Their <span className="italic text-[#D97757]">Story</span>
          </h2>
        </Reveal>

        <Reveal delay={0.15} className="mt-12 max-w-xl">
          {status === "done" ? (
            <div className="flex items-center gap-3 rounded-full border border-[#3A5A40] bg-[#3A5A40]/25 px-6 py-4" data-testid="waitlist-success">
              <Check size={18} strokeWidth={2} className="text-[#8FB996]" aria-hidden="true" />
              <p className="text-sm font-semibold">You're on the list — the first tale is on us.</p>
            </div>
          ) : (
            <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row" data-testid="waitlist-form">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                data-testid="waitlist-email-input"
                className="w-full flex-1 rounded-full border border-[#FDFBF7]/25 bg-transparent px-6 py-3.5 text-sm text-[#FDFBF7] placeholder:text-[#FDFBF7]/40 focus:border-[#D97757] focus:outline-none"
              />
              <button
                type="submit"
                disabled={status === "sending"}
                data-testid="waitlist-submit-button"
                className="flex items-center justify-center gap-2 rounded-full bg-[#D97757] px-8 py-3.5 text-sm font-semibold text-[#FDFBF7] transition-all duration-300 hover:-translate-y-0.5 hover:bg-[#c5663f] disabled:opacity-60"
              >
                {status === "sending" ? "Joining…" : "Get early access"}
                <ArrowRight size={16} strokeWidth={2} aria-hidden="true" />
              </button>
            </form>
          )}
          {status === "error" && (
            <p className="mt-3 text-sm text-[#D97757]" data-testid="waitlist-error">
              Something went wrong — please try again.
            </p>
          )}
        </Reveal>

        <div className="mt-24 flex flex-col items-start justify-between gap-8 border-t border-[#FDFBF7]/15 pt-10 sm:flex-row sm:items-center">
          <Logo dark />
          <p className="text-xs font-semibold text-[#FDFBF7]/50" data-testid="footer-copyright">
            © {new Date().getFullYear()} FablePress. Printed with love, powered by Raspberry Pi.
          </p>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
