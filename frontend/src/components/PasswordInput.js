import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Eye, EyeOff } from "lucide-react";

export default function PasswordInput({ testId, ...props }) {
    const [show, setShow] = useState(false);
    return (
        <div className="relative">
            <Input {...props} type={show ? "text" : "password"} className={`h-11 bg-white pr-11 ${props.className || ""}`} data-testid={testId} />
            <button type="button" onClick={() => setShow((s) => !s)} tabIndex={-1}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-brand-ink2 hover:text-brand-ink transition-colors"
                aria-label={show ? "Hide password" : "Show password"} data-testid={`${testId}-toggle`}>
                {show ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
        </div>
    );
}
