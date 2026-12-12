.pragma library

function direction(event) {
    if (event.modifiers !== Qt.NoModifier) return "";
    switch (event.key) {
    case Qt.Key_H: case Qt.Key_Left: return "left";
    case Qt.Key_L: case Qt.Key_Right: return "right";
    case Qt.Key_J: case Qt.Key_Down: return "down";
    case Qt.Key_K: case Qt.Key_Up: return "up";
    default: return "";
    }
}

function vertical(event) {
    const d = direction(event);
    return d === "down" ? 1 : d === "up" ? -1 : 0;
}

function scroll(view, event) {
    const step = vertical(event);
    if (!step) return;
    view.cancelFlick();
    view.contentY = Math.max(view.originY, Math.min(view.originY + view.contentHeight - view.height,
                                                   view.contentY + step * 64));
    event.accepted = true;
}
