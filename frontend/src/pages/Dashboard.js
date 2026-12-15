import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import api from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import {
    AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
    AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Loader2, Plus, Trash2, BookOpen } from "lucide-react";
import { toast } from "sonner";

export default function Dashboard() {
    const { user } = useAuth();
    const navigate = useNavigate();
    const [books, setBooks] = useState(null);
    const [toDelete, setToDelete] = useState(null);

    const load = async () => {
        try {
            const { data } = await api.get("/storybooks");
            setBooks(data);
        } catch (_) {
            setBooks([]);
        }
    };
    useEffect(() => {
        load();
        const t = setInterval(() => {
            setBooks((b) => {
                if (b && b.some((x) => x.status === "generating")) load();
                return b;
            });
        }, 6000);
        return () => clearInterval(t);
    }, []);

    const remove = async () => {
        const id = toDelete;
        setToDelete(null);
        try {
            await api.delete(`/storybooks/${id}`);
            setBooks((b) => b.filter((x) => x.id !== id));
            toast.success("Storybook removed.");
        } catch (_) {
            toast.error("Could not delete storybook.");
        }
    };

    return (
        <div className="min-h-screen bg-brand-bg">
            <Navbar />
            <div className="max-w-6xl mx-auto px-6 py-14">
                <div className="flex flex-wrap items-end justify-between gap-4 mb-10">
                    <div>
                        <p className="text-xs tracking-[0.3em] uppercase text-brand-sage font-medium mb-2">
                            Peace be with you, {user?.name?.split(" ")[0] || "friend"}
                        </p>
                        <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight">My Storybooks</h1>
                    </div>
                    <div className="flex gap-3">
                        <Link to="/orders">
                            <Button variant="outline" className="rounded-full h-11 px-6" data-testid="dashboard-orders">My Orders</Button>
                        </Link>
                        <Button onClick={() => navigate("/create")}
                            className="bg-brand-sand hover:bg-brand-sandDark text-white rounded-full h-11 px-6 gap-2"
                            data-testid="dashboard-create">
                            <Plus className="w-4 h-4" /> New Storybook
                        </Button>
                    </div>
                </div>

                {books === null ? (
                    <div className="flex justify-center py-24"><Loader2 className="w-8 h-8 animate-spin text-brand-sand" /></div>
                ) : books.length === 0 ? (
                    <div className="text-center py-24 border border-dashed border-brand-sandLight rounded-3xl bg-white/50" data-testid="empty-state">
                        <BookOpen className="w-10 h-10 text-brand-sandLight mx-auto mb-5" strokeWidth={1.5} />
                        <h2 className="font-serif text-3xl font-medium">No storybooks yet</h2>
                        <p className="text-brand-ink2 mt-2 mb-6">Create your first personalized storybook.</p>
                        <Link to="/create">
                            <Button className="bg-brand-sage hover:bg-brand-sageDark text-white rounded-full h-11 px-7" data-testid="empty-create">
                                Create a Storybook
                            </Button>
                        </Link>
                    </div>
                ) : (
                    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6" data-testid="books-grid">
                        {books.map((b, i) => (
                            <motion.div key={b.id}
                                initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
                                transition={{ duration: 0.4, delay: i * 0.05 }}
                                className="group relative">
                                <Link to={`/${b.is_paid ? "book" : "preview"}/${b.id}`} data-testid={`book-card-${b.id}`}
                                    className="block rounded-xl overflow-hidden border border-black/5 bg-white soft-shadow transition-transform duration-200 hover:-translate-y-1">
                                    <div className="aspect-[3/4] bg-brand-bgAlt overflow-hidden relative">
                                        {b.cover_image ? (
                                            <img src={b.cover_image} alt={b.title}
                                                className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105" />
                                        ) : (
                                            <div className="w-full h-full flex items-center justify-center">
                                                {b.status === "generating" ? <Loader2 className="w-8 h-8 text-brand-sand animate-spin" /> : <BookOpen className="w-10 h-10 text-brand-sandLight" />}
                                            </div>
                                        )}
                                        <span className={`absolute bottom-3 left-3 px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide ${
                                            b.is_paid ? "bg-brand-sage text-white" : b.status === "generating" ? "bg-brand-gold text-brand-ink" : b.status === "ready" ? "bg-white/90 text-brand-ink2" : "bg-destructive/90 text-white"
                                        }`} data-testid={`book-status-${b.id}`}>
                                            {b.status === "generating" ? (b.is_paid ? "Finishing illustrations…" : "Creating preview…") : b.is_paid ? "Purchased" : b.status === "ready" ? "Preview" : b.status === "refused" ? "Declined" : "Failed"}
                                        </span>
                                    </div>
                                    <div className="p-4">
                                        <p className="text-[11px] tracking-[0.15em] uppercase text-brand-sage font-medium">{b.occasion}</p>
                                        <h3 className="font-serif text-xl font-medium leading-snug mt-1 line-clamp-2">{b.title}</h3>
                                        <p className="text-sm text-brand-ink2 mt-1">For {b.recipient_name}</p>
                                    </div>
                                </Link>
                                <button onClick={() => setToDelete(b.id)}
                                    data-testid={`delete-book-${b.id}`}
                                    className="absolute top-3 right-3 p-2 rounded-full bg-white/90 text-brand-ink2 hover:text-destructive opacity-100 sm:opacity-0 sm:group-hover:opacity-100 transition-opacity soft-shadow">
                                    <Trash2 className="w-4 h-4" />
                                </button>
                            </motion.div>
                        ))}
                    </div>
                )}
            </div>

            <AlertDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)}>
                <AlertDialogContent data-testid="delete-dialog">
                    <AlertDialogHeader>
                        <AlertDialogTitle className="font-serif text-2xl">Delete this storybook?</AlertDialogTitle>
                        <AlertDialogDescription>This keepsake will be permanently removed. This cannot be undone.</AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                        <AlertDialogCancel data-testid="delete-cancel">Keep it</AlertDialogCancel>
                        <AlertDialogAction onClick={remove} className="bg-destructive hover:bg-destructive/90" data-testid="delete-confirm">
                            Delete
                        </AlertDialogAction>
                    </AlertDialogFooter>
                </AlertDialogContent>
            </AlertDialog>
        </div>
    );
}
