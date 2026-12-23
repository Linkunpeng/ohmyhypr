pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes

// Three independent segments keep clicks between them available to the desktop.
Item {
    id: segment
    required property var design
    required property var modules
    required property var names
    required property var placement
    readonly property var sizes: {
        const result = {};
        for (const tile of cells.children) {
            if (tile.module)
                result[tile.modelData] = {full: tile.module.implicitWidth, compact: tile.module.compactWidth};
        }
        return result;
    }
    implicitWidth: placement.width
    visible: width > 0
    clip: true
    implicitHeight: segment.design.boxHeight

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: segment.design.background
            PathRectangle { width: segment.width; height: segment.height; radius: segment.design.radius }
        }
        ShapePath {
            id: border
            readonly property real w: segment.width
            readonly property real h: segment.height
            readonly property int r: segment.design.radius
            strokeWidth: -1
            fillColor: segment.design.border
            // Outer bottom corners (r) minus the padding box's corners (r - 2, raised by 2).
            PathSvg {
                path: border.r < 2 ? `M 0 ${border.h - 2} h ${border.w} v 2 H 0 Z`
                    : `M 0 ${border.h - border.r} A ${border.r} ${border.r} 0 0 0 ${border.r} ${border.h}`
                    + ` L ${border.w - border.r} ${border.h} A ${border.r} ${border.r} 0 0 0 ${border.w} ${border.h - border.r}`
                    + ` A ${border.r - 2} ${border.r - 2} 0 0 1 ${border.w - border.r + 2} ${border.h - 2}`
                    + ` L ${border.r - 2} ${border.h - 2} A ${border.r - 2} ${border.r - 2} 0 0 1 0 ${border.h - border.r} Z`
            }
        }
    }

    Item {
        id: cells
        anchors.fill: parent
        Repeater {
            model: segment.names
            delegate: Item {
                id: cell
                required property string modelData
                readonly property alias module: loader.item
                readonly property var slot: segment.placement.items[modelData]
                x: slot?.x ?? 0
                y: 2
                width: slot?.width ?? 0
                height: segment.design.moduleHeight
                visible: width > 0

                Rectangle {
                    visible: !!cell.slot?.divider
                    x: -segment.design.spacing - 1
                    anchors.verticalCenter: parent.verticalCenter
                    width: 1
                    height: Math.round(parent.height / 2)
                    color: segment.design.inactive
                    opacity: 0.6
                }
                Loader {
                    id: loader
                    anchors.fill: parent
                    clip: true
                    sourceComponent: segment.modules[cell.modelData]
                }
            }
        }
    }
}
