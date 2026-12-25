import { readFileSync, existsSync } from "node:fs";
const PRIORITY = [
    "character",
    "product",
    "prop",
    "location",
    "schematic",
    "reference",
    "first_frame"
];
const MIME = {
    png: "image/png",
    jpg: "image/jpeg",
    jpeg: "image/jpeg",
    webp: "image/webp",
    gif: "image/gif",
    mp4: "video/mp4"
};
export function resolveRefUrl(src) {
    if (/^(https?:|data:)/.test(src)) return src;
    if (existsSync(src)) {
        const ext = src.split(".").pop()?.toLowerCase() ?? "png";
        const mime = MIME[ext] ?? "image/png";
        return `data:${mime};base64,${readFileSync(src).toString("base64")}`;
    }
    return src;
}
export function orderAndCap(refs, maxRefs = 10) {
    const sorted = [
        ...refs
    ].sort((a, b)=>PRIORITY.indexOf(a.role) - PRIORITY.indexOf(b.role));
    return {
        kept: sorted.slice(0, maxRefs),
        dropped: sorted.slice(maxRefs)
    };
}
const ROLE_LABEL = {
    character: "character sheet",
    product: "product sheet",
    prop: "prop sheet",
    location: "location",
    schematic: "top-down layout map",
    first_frame: "first frame",
    reference: "reference"
};
export function referenceLegend(refs) {
    if (!refs.length) return "";
    const lines = refs.map((r, i)=>`Image ${i + 1} = @${r.handle} (${ROLE_LABEL[r.role]})`);
    return `References: ${lines.join(". ")}.`;
}
