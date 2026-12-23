.pragma library

const defaults = {
    left: ["workspaces", "cava", "media", "title"],
    center: ["notifications", "clock", "quota"],
    right: ["tray", "network", "hardware", "audio", "gpu"]
}
const sides = ["left", "center", "right"]
const names = [...defaults.left, ...defaults.center, ...defaults.right, "launcher", "power"]

// Explicit positions win over defaults when moving a module across sections.
function sections(config) {
    // Do not start default collectors while waiting for the first config.
    if (config === null) return {left: [], center: [], right: []}
    const chosen = new Set()
    const result = {}
    for (const explicit of [true, false]) {
        for (const side of sides) {
            if (Array.isArray(config?.[side]) !== explicit) continue
            result[side] = (explicit ? config[side] : defaults[side]).filter(name => {
                if (!names.includes(name) || chosen.has(name)) return false
                chosen.add(name)
                return true
            })
        }
    }
    return result
}

function needsMetrics(layout) {
    return sides.some(side => layout[side].some(name => ["network", "hardware", "gpu"].includes(name)))
}

// Every width comes from the unabridged content, never from the previous layout.
// Keep the center aligned until a side segment actually needs the space.
function fit(width, sections, sizes, spacing) {
    const padding = 4
    const gap = spacing * 2
    const widths = {}
    for (const name of names)
        widths[name] = Math.ceil(sizes[name]?.full ?? 0)

    function section(side) {
        const items = {}
        let x = padding
        for (const name of sections[side]) {
            if (!widths[name]) continue
            const divider = x > padding && side !== "left"
            if (x > padding) x += divider ? gap + 1 : spacing
            items[name] = {x: x, width: widths[name], divider: divider}
            x += widths[name]
        }
        return {items: items, width: x > padding ? x + padding : 0, x: 0}
    }

    // Recompute gaps when a section or a module vanishes entirely.
    function overflow() {
        let total = -gap
        for (const side of sides) {
            const size = section(side).width
            if (size) total += size + gap
        }
        return total - width
    }

    let excess = overflow()
    for (const name of ["title", "media", "notifications"]) {
        if (excess <= 0) break
        const minimum = sizes[name]?.compact || 64
        const shrink = Math.max(0, Math.min(widths[name] - minimum, excess))
        widths[name] -= shrink
        excess -= shrink
    }
    for (const name of ["workspaces", "network", "tray", "gpu", "clock"]) {
        if (excess <= 0) break
        const compact = sizes[name]?.compact
        if (!compact || compact >= widths[name]) continue
        excess -= widths[name] - compact
        widths[name] = compact
    }
    for (const name of ["title", "media", "cava", "gpu", "hardware", "quota", "tray",
                        "power", "launcher", "network", "audio", "notifications", "workspaces", "clock"]) {
        if (excess <= 0) break
        if (!widths[name]) continue
        widths[name] = 0
        excess = overflow()
    }

    const left = section("left")
    const center = section("center")
    const right = section("right")
    right.x = width - right.width
    center.x = Math.max(left.width ? left.width + gap : 0,
                        Math.min(Math.round((width - center.width) / 2),
                                 right.x - center.width - (right.width ? gap : 0)))
    return {left: left, center: center, right: right}
}
