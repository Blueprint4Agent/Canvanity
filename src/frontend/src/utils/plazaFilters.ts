export const PLAZA_FILTER_LIMIT = 3;

export function plazaFilters(params: URLSearchParams) {
    const normalized = new URLSearchParams(params);
    const kind = params.get("kind") ?? params.get("view");
    normalized.delete("view");
    normalized.delete("kind");
    if (kind === "board" || kind === "boards") normalized.set("kind", "board");
    if (kind === "canvas" || kind === "canvases") normalized.set("kind", "canvas");
    for (const key of ["interest_id", "tag_id"]) {
        const ids = [...new Set(params.getAll(key).filter(Boolean))];
        normalized.delete(key);
        for (const id of ids.slice(0, PLAZA_FILTER_LIMIT)) normalized.append(key, id);
    }
    if (normalized.has("tag_id") && normalized.get("kind") === "board")
        normalized.set("kind", "canvas");
    return normalized;
}
