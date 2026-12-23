export const PLAZA_FILTER_LIMIT = 3;

export function plazaFilters(params: URLSearchParams) {
    const normalized = new URLSearchParams(params);
    normalized.delete("view");
    normalized.delete("kind");
    for (const key of ["interest_id", "tag_id"]) {
        const ids = [...new Set(params.getAll(key).filter(Boolean))];
        normalized.delete(key);
        for (const id of ids.slice(0, PLAZA_FILTER_LIMIT)) normalized.append(key, id);
    }
    return normalized;
}
