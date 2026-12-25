import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
export function openfieldHome() {
    return process.env.OPENFIELD_HOME || join(homedir(), ".openfield");
}
function storePath() {
    return join(openfieldHome(), "characters.json");
}
function load() {
    const p = storePath();
    if (!existsSync(p)) return {};
    try {
        return JSON.parse(readFileSync(p, "utf8"));
    } catch  {
        return {};
    }
}
function save(store) {
    mkdirSync(openfieldHome(), {
        recursive: true
    });
    writeFileSync(storePath(), JSON.stringify(store, null, 2));
}
export function listCharacters() {
    return Object.values(load());
}
export function getCharacter(id) {
    return load()[id];
}
export function upsertCharacter(c) {
    if (!c.id) throw new Error("character needs an id");
    const store = load();
    store[c.id] = {
        ...store[c.id],
        ...c
    };
    save(store);
    return store[c.id];
}
export function removeCharacter(id) {
    const store = load();
    if (!store[id]) return false;
    delete store[id];
    save(store);
    return true;
}
export function identityPhrase(c) {
    const traits = c.traits ? `, ${c.traits}` : "";
    return `${c.name}, the same consistent character${traits}, identical face and appearance across every shot`;
}
