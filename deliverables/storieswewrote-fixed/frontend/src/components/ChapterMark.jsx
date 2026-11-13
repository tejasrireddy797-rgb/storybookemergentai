const ChapterMark = ({ dark = false }) => (
    <div className="flex items-center gap-3 mt-4" aria-hidden="true">
        <span className={`h-px w-10 ${dark ? "bg-white/30" : "bg-brand-sand/70"}`} />
        <svg width="26" height="16" viewBox="0 0 26 16" fill="none" className="text-brand-gold">
            <path d="M13 3.2C10.5 1.3 6.6 0.8 2.2 1.7v11.8c4.4-.9 8.3-.4 10.8 1.5 2.5-1.9 6.4-2.4 10.8-1.5V1.7C19.4.8 15.5 1.3 13 3.2Z" stroke="currentColor" strokeWidth="1.1" />
            <path d="M13 3.2V15" stroke="currentColor" strokeWidth="0.9" />
        </svg>
        <span className={`h-px w-10 ${dark ? "bg-white/30" : "bg-brand-sand/70"}`} />
    </div>
);

export const Eyebrow = ({ children, dark = false }) => (
    <p className={`text-[11px] font-semibold uppercase tracking-[0.3em] ${dark ? "text-brand-gold" : "text-brand-sage"}`}>
        {children}
    </p>
);

export default ChapterMark;
