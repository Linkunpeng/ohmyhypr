export const inject = ["deepseekAccount"];

export async function apply(ctx) {
    let balance = null;
    try {
        balance = await ctx.deepseekAccount.getBalance({
            version: "0.1.0",
            locale: Intl.DateTimeFormat().resolvedOptions().locale,
            timezoneOffsetSeconds: -new Date().getTimezoneOffset() * 60,
        });
    } catch {
        // Account or network errors leave this provider hidden.
    }
    process.stdout.write(JSON.stringify({ ohmyhyprDshBalance: balance }) + "\n");
}
