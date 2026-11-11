import Logo from "./Logo";

const links = [
  { label: "How it works", href: "#how-it-works", testId: "nav-how-it-works" },
  { label: "Story paths", href: "#story-paths", testId: "nav-story-paths" },
  { label: "Storybooks", href: "#storybooks", testId: "nav-storybooks" },
  { label: "The Press", href: "#the-press", testId: "nav-the-press" },
  { label: "Praise", href: "#praise", testId: "nav-praise" },
];

const Nav = () => (
  <header className="fixed inset-x-0 top-0 z-50 border-b border-white/40 bg-[#FDFBF7]/80 backdrop-blur-xl" data-testid="site-nav">
    <nav className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4 lg:px-10">
      <Logo />
      <div className="hidden items-center gap-9 md:flex">
        {links.map((l) => (
          <a
            key={l.href}
            href={l.href}
            data-testid={l.testId}
            className="text-sm font-semibold text-[#59646D] transition-colors duration-300 hover:text-[#3A5A40]"
          >
            {l.label}
          </a>
        ))}
      </div>
      <a
        href="#waitlist"
        data-testid="nav-waitlist-button"
        className="rounded-full bg-[#3A5A40] px-6 py-2.5 text-sm font-semibold text-[#FDFBF7] shadow-[0_8px_24px_rgba(58,90,64,0.25)] transition-all duration-300 hover:-translate-y-0.5 hover:bg-[#2C4A32]"
      >
        Join the waitlist
      </a>
    </nav>
  </header>
);

export default Nav;
