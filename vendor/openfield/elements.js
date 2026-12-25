import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { join, extname } from "node:path";
import { projectDir, assetDir } from "./projects.js";
export const HANDLE_RE = /^[a-z][a-z0-9_]{1,30}$/;
function elementsPath(projectId) {
    return join(projectDir(projectId), "elements.json");
}
function load(projectId) {
    const p = elementsPath(projectId);
    if (!existsSync(p)) return {};
    try {
        return JSON.parse(readFileSync(p, "utf8"));
    } catch  {
        return {};
    }
}
function save(projectId, store) {
    mkdirSync(projectDir(projectId), {
        recursive: true
    });
    writeFileSync(elementsPath(projectId), JSON.stringify(store, null, 2));
}
export function listElements(projectId) {
    return Object.values(load(projectId));
}
export function getElement(projectId, handle) {
    return load(projectId)[handle];
}
export function upsertElement(projectId, input) {
    if (!HANDLE_RE.test(input.handle)) throw new Error(`bad handle "${input.handle}" — must match ${HANDLE_RE}`);
    const store = load(projectId);
    const prev = store[input.handle];
    const el = {
        handle: input.handle,
        type: input.type,
        displayName: input.displayName ?? prev?.displayName ?? input.handle,
        aliases: input.aliases ?? prev?.aliases ?? [],
        description: input.description ?? prev?.description ?? "",
        status: prev?.status ?? "draft",
        parentHandle: input.parentHandle ?? prev?.parentHandle,
        versions: prev?.versions ?? [],
        currentVersion: prev?.currentVersion
    };
    store[input.handle] = el;
    save(projectId, store);
    return el;
}
export function addVersion(projectId, handle, data, opts = {}) {
    const store = load(projectId);
    const el = store[handle];
    if (!el) throw new Error(`no element @${handle} in project`);
    if (el.status === "locked") throw new Error(`@${handle} is locked — fork a variant to change it`);
    const versionNo = (el.versions.at(-1)?.versionNo ?? 0) + 1;
    mkdirSync(assetDir(projectId), {
        recursive: true
    });
    const ext = (opts.ext ?? "png").replace(/^\./, "");
    const storagePath = join(assetDir(projectId), `${handle}_v${versionNo}.${ext}`);
    writeFileSync(storagePath, data);
    const v = {
        versionNo,
        storagePath,
        source: opts.source ?? "uploaded",
        recipeKey: opts.recipeKey,
        notes: opts.notes
    };
    el.versions.push(v);
    el.currentVersion = versionNo;
    if (el.status === "draft") el.status = "testing";
    store[handle] = el;
    save(projectId, store);
    return v;
}
export function addVersionRef(projectId, handle, storagePath, opts = {}) {
    const store = load(projectId);
    const el = store[handle];
    if (!el) throw new Error(`no element @${handle} in project`);
    const versionNo = (el.versions.at(-1)?.versionNo ?? 0) + 1;
    const v = {
        versionNo,
        storagePath,
        source: opts.source ?? "uploaded",
        notes: opts.notes
    };
    el.versions.push(v);
    el.currentVersion = versionNo;
    if (el.status === "draft") el.status = "testing";
    store[handle] = el;
    save(projectId, store);
    return v;
}
export function lockElement(projectId, handle) {
    const store = load(projectId);
    const el = store[handle];
    if (!el) throw new Error(`no element @${handle}`);
    if (!el.currentVersion) throw new Error(`@${handle} has no version to lock`);
    el.status = "locked";
    store[handle] = el;
    save(projectId, store);
    return el;
}
export function forkVariant(projectId, parentHandle, newHandle, description) {
    const parent = getElement(projectId, parentHandle);
    if (!parent) throw new Error(`no parent @${parentHandle}`);
    return upsertElement(projectId, {
        handle: newHandle,
        type: parent.type,
        displayName: parent.displayName,
        description: description ?? parent.description,
        parentHandle
    });
}
const TYPE_ROLE = {
    character: "character",
    product: "product",
    prop: "prop",
    wardrobe: "prop",
    location: "location",
    schematic: "schematic",
    audio: "reference"
};
function currentPath(el) {
    return el.versions.find((v)=>v.versionNo === el.currentVersion)?.storagePath;
}
export function resolveHandles(projectId, text) {
    const store = load(projectId);
    const byAlias = new Map();
    for (const el of Object.values(store)){
        byAlias.set(el.handle, el);
        for (const a of el.aliases)byAlias.set(a.toLowerCase(), el);
    }
    const found = new Map();
    for (const m of text.matchAll(/@([a-z][a-z0-9_]*)/gi)){
        const el = byAlias.get(m[1].toLowerCase());
        if (el) found.set(el.handle, el);
    }
    return [
        ...found.values()
    ];
}
export function elementsToRefs(elements) {
    const refs = [];
    for (const el of elements){
        if (el.type === "audio") continue;
        const src = currentPath(el);
        if (src) refs.push({
            handle: el.handle,
            role: TYPE_ROLE[el.type],
            src
        });
    }
    return refs;
}
export function buildManifest(projectId) {
    return listElements(projectId).map((el)=>({
            handle: el.handle,
            type: el.type,
            desc: el.description,
            locked: el.status === "locked"
        }));
}
export function extFromName(name) {
    return (extname(name) || ".png").replace(/^\./, "");
}
export function createSchematic(projectId, locationHandle, description) {
    const loc = getElement(projectId, locationHandle);
    if (!loc) throw new Error(`no location @${locationHandle}`);
    return upsertElement(projectId, {
        handle: `${locationHandle}_schematic`,
        type: "schematic",
        displayName: `${loc.displayName} — schematic`,
        description: description ?? `top-down layout map of ${loc.displayName}; positions fixed and identical across all cuts`,
        parentHandle: locationHandle
    });
}
