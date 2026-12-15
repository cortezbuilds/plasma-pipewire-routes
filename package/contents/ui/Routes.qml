pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var graph
    spacing: Kirigami.Units.largeSpacing
    readonly property var streams: graph.routes || []
    readonly property var paths: {
        const rows = []
        for (const stream of streams) {
            for (const path of stream.paths) rows.push(path)
        }
        return rows.length ? rows : (graph.defaultPaths || [])
    }

    PC.Label {
        Layout.fillWidth: true
        font.weight: Font.DemiBold
        text: root.streams.length ? qsTr("Application routes") : qsTr("Default route")
    }
    Repeater {
        model: root.paths.length
        delegate: Rectangle {
            id: card
            required property int index
            readonly property var path: root.paths[index]
            readonly property bool live: !!path?.active && root.streams.length > 0
            readonly property color ink: live ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.textColor
            Layout.fillWidth: true
            implicitHeight: chain.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallSpacing * 2
            color: Qt.alpha(ink, live ? 0.07 : 0.045)
            border.color: Qt.alpha(ink, 0.16)
            ColumnLayout {
                id: chain
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Kirigami.Units.largeSpacing
                spacing: 0
                Repeater {
                    model: card.path?.hops.length || 0
                    delegate: RowLayout {
                        id: row
                        required property int index
                        readonly property var node: root.graph.nodes?.[card.path?.hops[index]] || ({})
                        readonly property bool app: index === 0 && root.streams.length > 0
                        readonly property bool last: index === (card.path?.hops.length || 0) - 1
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Item {
                            Layout.preferredWidth: Kirigami.Units.gridUnit
                            Layout.fillHeight: true
                            Rectangle {
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: row.index ? 0 : parent.height / 2
                                width: 2
                                height: (row.index ? parent.height / 2 : 0) + (row.last ? 0 : parent.height / 2)
                                color: Qt.alpha(card.ink, 0.42)
                            }
                            Rectangle {
                                anchors.centerIn: parent
                                implicitWidth: Kirigami.Units.smallSpacing * 3
                                implicitHeight: implicitWidth
                                radius: row.last ? 2 : width / 2
                                color: card.live ? card.ink : Kirigami.Theme.backgroundColor
                                border.color: card.ink
                                border.width: 2
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: Kirigami.Units.smallSpacing
                            Layout.bottomMargin: Kirigami.Units.smallSpacing
                            spacing: 2
                            PC.Label {
                                Layout.fillWidth: true
                                textFormat: Text.PlainText
                                text: row.node.label || ""
                                wrapMode: Text.Wrap
                                font.weight: row.app || row.last ? Font.DemiBold : Font.Normal
                            }
                            PC.Label {
                                Layout.fillWidth: true
                                textFormat: Text.PlainText
                                text: [row.app ? (card.live ? qsTr("Active link") : card.path?.cycle ? qsTr("Loop detected")
                                       : row.last ? qsTr("No linked output") : qsTr("No active path")) : row.node.kind,
                                       row.node.state, row.node.muted ? qsTr("Muted") : row.node.zero ? qsTr("Zero volume") : "",
                                       row.node.channels ? qsTr("%1 ch").arg(row.node.channels) : "",
                                       row.node.rate ? qsTr("%1 kHz").arg(row.node.rate / 1000) : "",
                                       row.node.default ? qsTr("Default") : ""].filter(Boolean).join("  ·  ")
                                font: Kirigami.Theme.smallFont
                                opacity: 0.85
                                wrapMode: Text.Wrap
                            }
                        }
                    }
                }
            }
        }
    }
    PC.Label {
        Layout.fillWidth: true
        text: !root.streams.length ? qsTr("Start playback to see the route each app takes. Apps can bypass the default output.")
            : qsTr("An active link shows where PipeWire is sending a stream. It does not measure sound at the speakers.")
        wrapMode: Text.Wrap
        opacity: 0.8
    }
}
