import PageShell from "@/components/PageShell";
import { LEGAL_PAGES, LEGAL_UPDATED } from "@/lib/legal";

export default function Legal({ slug }) {
    const page = LEGAL_PAGES[slug];
    return (
        <PageShell eyebrow={page.eyebrow} title={page.title} intro={page.intro} testId={`legal-${slug}`}>
            <p className="text-sm text-brand-ink2 mb-10">Last updated {LEGAL_UPDATED}</p>
            <div className="space-y-10">
                {page.sections.map((s) => (
                    <section key={s.h} className="relative pl-6 border-l-2 border-brand-sandLight">
                        <h2 className="font-serif text-2xl md:text-3xl font-medium">{s.h}</h2>
                        <ul className="mt-3 space-y-2.5">
                            {s.p.map((line, i) => (
                                <li key={i} className="text-base text-brand-ink2 leading-relaxed">{line}</li>
                            ))}
                        </ul>
                    </section>
                ))}
            </div>
        </PageShell>
    );
}
