.pragma library

// Snapshot the consent once, before the checkboxes reset. Neither transport
// receives provider configuration, keys, or unselected desktop data.
function plan(provider, scopes, confirmed, question) {
    if (!provider?.name || (!provider.local && scopes.length && !confirmed)) return null;
    const args = ["ask", "--stdin", "--jsonl", "--no-context", "--provider", provider.name];
    for (const scope of scopes) {
        if (!["windows", "clipboard", "selection"].includes(scope)) return null;
        args.push("--" + scope);
    }
    const allowRemote = scopes.length > 0 && !provider.local;
    if (allowRemote) args.push("--allow-remote-context");
    return {args, payload: {method: "ask", prompt: question.replace(/[\r\n]+/g, " "),
                            provider: provider.name, scopes: scopes.slice(), allow_remote_context: allowRemote}};
}

// A null message means a disconnect or malformed JSON. After submission only
// an explicit direct reply before the first chunk guarantees no provider call.
function next(phase, message, session, display) {
    if (phase === "connecting") return "cli";
    if (phase === "hello") {
        return message?.ready === true && message.session === session && message.display === display
            ? "submit" : "cli";
    }
    if (phase !== "submitted" && phase !== "streaming") return "ignore";
    if (message?.direct === true && phase === "submitted" && Object.keys(message).length === 1) return "cli";
    if (typeof message?.error === "string") return "error";
    if (message?.done === true) return "done";
    if (typeof message?.text === "string") return "chunk";
    return "interrupted";
}
