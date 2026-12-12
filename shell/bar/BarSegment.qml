import QtQuick
import QtQuick.Shapes
import "../services"

// Three independent segments keep clicks between them available to the desktop.
Item {
    id: segment
    default property alias content: row.data
    implicitWidth: row.implicitWidth + 8
    implicitHeight: BarStyle.boxHeight

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: BarStyle.background
            PathRectangle { width: segment.width; height: segment.height; radius: BarStyle.radius }
        }
        ShapePath {
            id: border
            readonly property real w: segment.width
            readonly property real h: segment.height
            readonly property int r: BarStyle.radius
            strokeWidth: -1
            fillColor: BarStyle.border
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

    Row {
        id: row
        x: 4
        y: 2
        spacing: BarStyle.spacing
    }
}
