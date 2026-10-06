import { useEffect, useState } from "react";
import { API } from "../lib/api";

export function resolveStorybookImage(source) {
    if (!source) return { url: "", privateAsset: false };
    if (/^(data:image\/|blob:)/i.test(source)) return { url: source, privateAsset: false };
    const backend = new URL(API, window.location.origin);
    let url;
    try {
        url = new URL(source, `${backend.origin}/`);
    } catch (_) {
        return { url: "", privateAsset: false };
    }
    if (!["http:", "https:"].includes(url.protocol)) return { url: "", privateAsset: false };
    const privateAsset = url.origin === backend.origin && url.pathname.startsWith(`${backend.pathname}/`);
    return { url: url.href, privateAsset };
}

export default function StorybookImage({ src, shareToken, ...props }) {
    const [image, setImage] = useState(null);
    const token = shareToken ? "" : localStorage.getItem("fs_token");
    useEffect(() => {
        let active = true;
        let blobUrl;
        const controller = new AbortController();
        setImage(null);
        const load = async () => {
            try {
                const resolved = resolveStorybookImage(src);
                if (!resolved.privateAsset) {
                    if (active) setImage({ source: src, url: resolved.url });
                    return;
                }
                const response = await fetch(resolved.url, {
                    headers: token ? { Authorization: "Bearer " + token } : {},
                    credentials: "omit",
                    redirect: "error",
                    signal: controller.signal,
                });
                if (!response.ok) throw new Error("Image unavailable");
                const blob = await response.blob();
                if (!active) return;
                blobUrl = URL.createObjectURL(blob);
                setImage({ source: src, url: blobUrl });
            } catch (_) {
                // Failed private assets must never fall back to unauthenticated URLs.
            }
        };
        load();
        return () => {
            active = false;
            controller.abort();
            if (blobUrl) URL.revokeObjectURL(blobUrl);
        };
    }, [src, token, shareToken]);
    const direct = resolveStorybookImage(src);
    const url = image?.source === src ? image.url : direct.privateAsset ? "" : direct.url;
    return <img {...props} src={url || undefined} />;
}
