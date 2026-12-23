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
