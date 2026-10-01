import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import PageShell from "@/components/PageShell";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Loader2, Printer } from "lucide-react";

export default function Download() {
    const { id } = useParams();
    const navigate = useNavigate();
    const [unpaid, setUnpaid] = useState(false);

    useEffect(() => {
        api.get(`/storybooks/${id}`).then(({ data }) => {
            if (data.is_paid) navigate(`/print/${id}`, { replace: true });
            else setUnpaid(true);
        }).catch(() => navigate("/dashboard"));
    }, [id, navigate]);

    if (!unpaid) {
        return (
            <PageShell eyebrow="Print order" title="Preparing…" testId="print-redirect">
                <Loader2 className="w-8 h-8 animate-spin text-brand-sand" />
            </PageShell>
        );
    }

    return (
        <PageShell eyebrow="Print order" title="Order your printed storybook"
            intro="Preview your storybook, then pay for one printed copy with standard shipping included."
            testId="print-payment-required">
            <Printer className="w-10 h-10 text-brand-sandLight" />
            <div className="mt-8 flex gap-3">
                <Link to={`/checkout/${id}`}><Button className="rounded-full bg-brand-sand text-white h-11 px-6">Pay &amp; Print</Button></Link>
                <Link to={`/preview/${id}`}><Button variant="outline" className="rounded-full h-11 px-6">Back to preview</Button></Link>
            </div>
        </PageShell>
    );
}
