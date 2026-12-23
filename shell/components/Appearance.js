.pragma library

// A failed external sync can follow a successful commit. Retrying it must
// never submit the user's appearance changes a second time.
function saveResult(code, status, stdout, stderr, retry) {
    const ok = code === 0 && status === 0;
    let report = null;
    try { report = JSON.parse(stdout); } catch (_) {}
    const published = ok || retry || report?.saved === true;
    return {
        published,
        needsSync: published && !ok,
        error: ok ? "" : stderr.trim() || (published ? "外观已保存，外部同步失败" : "外观保存失败")
    };
}

// Each selection owns its exact preview and apply commands. Even after reopening
// the same file, an earlier request has a different identity.
function selection(preview, apply) {
    return { preview, apply, queued: false, ready: false };
}

function confirm(current) {
    if (!current) return null;
    if (current.ready) return current.apply;
    current.queued = true;
    return null;
}

function finish(current, token, valid) {
    if (!current || current !== token) return { stale: true };
    current.ready = valid;
    const save = valid && current.queued ? current.apply : null;
    current.queued = false;
    return { stale: false, save };
}

function validCatalog(result, screen) {
    return result?.screen === screen && Array.isArray(result.items) && typeof result.directory === "string";
}
