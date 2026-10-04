import { useEffect, useState } from "react";
import api from "./api";
import { STORYBOOK, money } from "./options";

export default function useStorybookPricing(enabled = true) {
    const [pricing, setPricing] = useState(null);
    const [error, setError] = useState(false);
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        if (!enabled) return;
        let active = true;
        setPricing(null);
        setError(false);
        api.get("/pricing").then(({ data }) => {
            const tier = data.tiers?.find((item) => item.id === STORYBOOK.id);
            if (!tier || !Number.isInteger(tier.print_amount) || tier.print_amount < 50 || tier.print_amount > 100000) {
                throw new Error("Invalid price");
            }
            if (active) setPricing(tier);
        }).catch(() => { if (active) setError(true); });
        return () => { active = false; };
    }, [enabled, attempt]);
    const price = pricing ? pricing.print_amount / 100 : null;
    return {
        pricing, price, error,
        priceLabel: price === null ? (error ? "Pricing unavailable" : "Loading price…") : money(price),
        retry: () => setAttempt((value) => value + 1),
    };
}
