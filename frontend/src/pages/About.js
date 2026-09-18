import { Link } from "react-router-dom";
import PageShell from "@/components/PageShell";
import { Button } from "@/components/ui/button";
import { Heart, ShieldCheck, BookOpen, Church } from "lucide-react";

const PILLARS = [
    { icon: Church, h: "Broadly Christian", d: "We serve believers across traditions — Catholic, Protestant, Orthodox, and more — with gentle, theologically respectful stories." },
    { icon: ShieldCheck, h: "Wholesome by design", d: "Three layers of safety guard every story: your request is screened, generation follows strict rules, and the finished book is reviewed." },
    { icon: BookOpen, h: "Scripture, honored", d: "We never invent or misrepresent Scripture. When a Bible verse is included, we use verified Scripture text or the exact text you provide." },
    { icon: Heart, h: "Made to be kept", d: "Print-ready PDFs and every illustration are yours to print, frame, and pass down." },
];

export default function About() {
    return (
        <PageShell eyebrow="About Stories We Wrote" title="Stories that point hearts toward God"
            intro="Stories We Wrote began with a simple wish: to give families a beautiful, personal way to celebrate God's goodness in the milestones of life — birthdays, baptisms, weddings, and quiet moments of encouragement."
            testId="about-page">
            <div className="rounded-[2rem] overflow-hidden soft-shadow border border-black/5 mb-12">
                <img src="https://images.unsplash.com/photo-1758687126981-417a59c589a9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA3MDR8MHwxfHNlYXJjaHwzfHxmYW1pbHklMjByZWFkaW5nJTIwYm9vayUyMHRvZ2V0aGVyfGVufDB8fHx8MTc4OTE3NzE4OHww&ixlib=rb-4.1.0&q=85"
                    alt="Family reading together" className="w-full h-72 object-cover" />
            </div>
            <div className="prose-like space-y-5 text-base md:text-lg text-brand-ink2 leading-relaxed">
                <p>
                    We're a small team of believers, parents, and storytellers. We watched families search for gifts that
                    were both personal and faithful — and found very little. So we built a way to write a one-of-a-kind
                    story for the people you love, illustrated page by page, and grounded in Christian values like love,
                    kindness, forgiveness, hope, and gratitude.
                </p>
                <p>
                    We use modern AI tools to write and paint, but the heart of every book is yours: the names, the
                    memories, the verse you chose, the prayer you wanted to say. Our job is to shape those gifts into
                    something beautiful — and to make sure nothing unwholesome ever slips onto a page.
                </p>
            </div>
            <div className="grid sm:grid-cols-2 gap-5 mt-12">
                {PILLARS.map((p) => (
                    <div key={p.h} className="bg-white rounded-2xl border border-black/5 soft-shadow p-6">
                        <p.icon className="w-6 h-6 text-brand-sand mb-3" strokeWidth={1.5} />
                        <h2 className="font-serif text-2xl font-medium">{p.h}</h2>
                        <p className="text-sm text-brand-ink2 mt-2 leading-relaxed">{p.d}</p>
                    </div>
                ))}
            </div>
            <div className="mt-14 text-center">
                <Link to="/create">
                    <Button className="h-12 px-8 rounded-full bg-brand-sage hover:bg-brand-sageDark text-white text-base" data-testid="about-cta">
                        Create your storybook
                    </Button>
                </Link>
            </div>
        </PageShell>
    );
}
