import { readFileSync, writeFileSync, mkdirSync, existsSync, rmSync } from "node:fs";
import { join } from "node:path";
import { openfieldHome } from "./soul.js";
function indexPath() {
    return join(openfieldHome(), "projects.json");
}
export function projectDir(id) {
    return join(openfieldHome(), "projects", id);
}
export function assetDir(id) {
    return join(projectDir(id), "assets");
}
function load() {
    const p = indexPath();
    if (!existsSync(p)) return {};
    try {
        return JSON.parse(readFileSync(p, "utf8"));
    } catch  {
        return {};
    }
}
function save(idx) {
    mkdirSync(openfieldHome(), {
        recursive: true
    });
    writeFileSync(indexPath(), JSON.stringify(idx, null, 2));
}
export function listProjects() {
    return Object.values(load());
}
export function getProject(id) {
    return load()[id];
}
export function slugId(name) {
    const base = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
    return base || "project";
}
export function createProject(input) {
    const idx = load();
    let id = input.id ?? slugId(input.name);
    let n = 2;
    while(idx[id])id = `${slugId(input.name)}-${n++}`;
    const project = {
        id,
        name: input.name,
        aspectRatio: input.aspectRatio ?? "16:9",
        targetRuntimeS: input.targetRuntimeS ?? 60,
        createdAt: input.createdAt
    };
    idx[id] = project;
    save(idx);
    mkdirSync(assetDir(id), {
        recursive: true
    });
    return project;
}
export function removeProject(id) {
    const idx = load();
    if (!idx[id]) return false;
    delete idx[id];
    save(idx);
    rmSync(projectDir(id), {
        recursive: true,
        force: true
    });
    return true;
}
