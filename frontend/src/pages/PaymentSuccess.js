import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api, { formatApiErrorDetail } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Loader2, CheckCircle2, AlertTriangle } from "lucide-react";

const MAX_POLLS = 8;

export default function PaymentSuccess() {
    const [params] = useSearchParams();
    const sessionId = params.get("session_id");
    const bookId = params.get("book");
    const [state, setState] = useState("checking");
    const [detail, setDetail] = useState("");
    const attempts = useRef(0);

    useEffect(() => {
        if (!sessionId) { setState("error"); return; }
        let timer;
        const poll = async () => {
            try {
                const { data } = await api.get(`/payments/status/${sessionId}`);
                if (data.payment_status === "paid") { setState("paid"); return; }
                if (data.status === "expired" || data.payment_status === "failed") { setState("failed"); return; }
            } catch (err) {
                if (err?.response) {
                    setDetail(formatApiErrorDetail(err));
                    setState("error");
                    return;
                }
            }
            attempts.current += 1;
            if (attempts.current >= MAX_POLLS) { setState("timeout"); return; }
            timer = setTimeout(poll, 2000);
        };
        poll();
        return () => clearTimeout(timer);
    }, [sessionId]);

    const views = {
        checking: [Loader2, "Confirming your payment…", "This takes just a moment. Please don't close this page.", "animate-spin text-brand-sand"],
        paid: [CheckCircle2, "Thank you — your storybook is unlocked!", "Your downloads and print options are ready. May this story be a blessing to the one who receives it.", "text-brand-sage"],
        failed: [AlertTriangle, "Payment didn't go through", "No charge was made. You can try again from your storybook's checkout page.", "text-destructive"],
        timeout: [AlertTriangle, "Still confirming…", "Your payment may still be processing. Check My Orders in a minute — your downloads and print options unlock automatically once confirmed.", "text-brand-gold"],
        error: [AlertTriangle, "We couldn't confirm your payment", detail || "We couldn't verify the payment session. Please check My Orders or try again from checkout.", "text-destructive"],
    };
    const [Icon, h, d, cls] = views[state];

    return (
        <PageShell eyebrow="Payment" title={h} intro={d} testId={`payment-${state}`}>
            <Icon className={`w-12 h-12 ${cls}`} strokeWidth={1.5} />
            <div className="mt-8 flex flex-wrap gap-3">
                {state === "paid" && bookId && (
                    <Link to={`/download/${bookId}`}>
                        <Button className="h-12 px-8 rounded-full bg-brand-sage hover:bg-brand-sageDark text-white text-base" data-testid="success-download">Open downloads & print</Button>
                    </Link>
                )}
                {(state === "failed") && bookId && (
                    <Link to={`/checkout/${bookId}`}>
                        <Button className="h-12 px-8 rounded-full bg-brand-sand text-white" data-testid="success-retry">Try again</Button>
                    </Link>
                )}
                <Link to="/orders">
                    <Button variant="outline" className="h-12 px-8 rounded-full" data-testid="success-orders">My Orders</Button>
                </Link>
            </div>
        </PageShell>
    );
}
