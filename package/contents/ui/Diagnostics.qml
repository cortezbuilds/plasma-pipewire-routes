pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

ColumnLayout {
    id: root
    required property var graph
    required property bool outputsPage
    signal setProfile(string serial, int profileIndex)
    property string selected: ""
    spacing: Kirigami.Units.smallSpacing

    Repeater {
        model: root.outputsPage && root.graph.tools?.profile ? root.graph.hdmi?.length || 0 : 0
        delegate: ColumnLayout {
            id: port
            required property int index
            readonly property var device: root.graph.hdmi?.[index] || ({})
            Layout.fillWidth: true
            PC.Label {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                font.weight: Font.DemiBold
                text: qsTr("%1 · HDMI / DP").arg(port.device.label || "")
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                Repeater {
                    model: port.device.options?.length || 0
                    delegate: PC.Button {
                        required property int index
                        readonly property var option: port.device.options?.[index] || ({})
                        Layout.fillWidth: true
                        objectName: "profile-" + port.device.serial + "-" + option.index
                        text: (option.selected ? "✓ " : "") + (option.label || "")
                        flat: true
                        checked: !!option.selected
                        Accessible.description: qsTr("Switch card profile for %1").arg(port.device.label)
                        onClicked: if (!option.selected) root.setProfile(port.device.serial, option.index)
                    }
                }
            }
            PC.Label {
                Layout.fillWidth: true
                font: Kirigami.Theme.smallFont
                opacity: 0.85
                text: (port.device.channels ? qsTr("Display reports %1 PCM channels. ").arg(port.device.channels) : "")
                      + qsTr("Switching profiles can interrupt other outputs on this card.")
                wrapMode: Text.Wrap
            }
            Kirigami.Separator { Layout.fillWidth: true }
        }
    }
    Repeater {
        model: root.outputsPage ? root.graph.outputs?.length || 0 : 0
        delegate: ColumnLayout {
            id: entry
            required property int index
            readonly property var node: root.graph.nodes?.[root.graph.outputs?.[index]] || ({})
            Layout.fillWidth: true
            PC.ItemDelegate {
                id: button
                objectName: "output-" + entry.index
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                readonly property bool open: entry.node.name === root.selected
                Accessible.name: title.text + ". " + summary.text
                Accessible.description: open ? qsTr("Hide device details") : qsTr("Show device details")
                onClicked: root.selected = open ? "" : entry.node.name
                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Kirigami.Icon {
                        source: entry.node.kind === "HDMI / DP" ? "video-display" : entry.node.kind === "Virtual" ? "audio-card" : "audio-speakers"
                        implicitWidth: Kirigami.Units.iconSizes.smallMedium
                        implicitHeight: implicitWidth
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        PC.Label {
                            id: title
                            Layout.fillWidth: true
                            text: entry.node.label || ""
                            textFormat: Text.PlainText
                            font.weight: entry.node.default ? Font.DemiBold : Font.Normal
                            wrapMode: Text.Wrap
                        }
                        PC.Label {
                            id: summary
                            Layout.fillWidth: true
                            text: [entry.node.default ? qsTr("Default") : "", entry.node.kind,
                                   entry.node.available === "no" ? qsTr("Disconnected") : entry.node.state,
                                   entry.node.muted ? qsTr("Muted") : entry.node.zero ? qsTr("Zero volume") : "",
                                   entry.node.channels ? qsTr("%1 ch").arg(entry.node.channels) : "",
                                   entry.node.rate ? qsTr("%1 kHz").arg(entry.node.rate / 1000) : ""].filter(Boolean).join("  ·  ")
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            opacity: 0.85
                            font: Kirigami.Theme.smallFont
                        }
                    }
                    Kirigami.Icon {
                        source: button.open ? "arrow-up" : "arrow-down"
                        implicitWidth: Kirigami.Units.iconSizes.small
                        implicitHeight: implicitWidth
                    }
                }
            }
            PC.Label {
                visible: button.open
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.largeSpacing
                textFormat: Text.PlainText
                text: [qsTr("Node %1 · %2").arg(entry.node.id).arg(entry.node.name), entry.node.profile,
                       entry.node.port ? qsTr("Port: %1").arg(entry.node.port) : "",
                       qsTr("Available: %1  ·  Muted: %2").arg(entry.node.available).arg(entry.node.muted == null ? qsTr("unknown") : entry.node.muted ? qsTr("yes") : qsTr("no")),
                       entry.node.error].filter(Boolean).join("\n")
                wrapMode: Text.Wrap
            }
            Kirigami.Separator { Layout.fillWidth: true }
        }
    }
    PC.Label {
        visible: root.outputsPage && !root.graph.outputs?.length
        Layout.fillWidth: true
        text: qsTr("No output nodes in this snapshot.")
        wrapMode: Text.Wrap
    }
    Repeater {
        model: root.outputsPage ? [] : root.messages
        delegate: ColumnLayout {
            id: message
            required property var modelData
            Layout.fillWidth: true
            Layout.bottomMargin: Kirigami.Units.largeSpacing
            PC.Label {
                Layout.fillWidth: true
                text: message.modelData[0]
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }
            PC.Label {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: message.modelData[1]
                wrapMode: Text.Wrap
            }
        }
    }
    readonly property var messages: {
        if (!graph.nodes) return graph.state === "loading" ? [] : [
            [qsTr("Troubleshooting"), qsTr("Run pw-dump in a terminal in your desktop session. The widget retries automatically.")],
            [qsTr("Required components"), qsTr("PipeWire utilities, Python 3 and the Plasma 5 Support executable data engine.")]
        ]
        const notes = graph.issues.concat(graph.notes)
        return [
            [qsTr("Observations"), notes.length ? notes.join("\n") : qsTr("No playback node or link errors reported. Idle and suspended devices are normal between streams.")],
            [qsTr("Default output"), graph.defaultName || qsTr("Not reported")],
            [qsTr("Playback streams"), qsTr("%1 active out of %2. Each stream may connect to more than one output.").arg(graph.active).arg(graph.routes.length)],
            [qsTr("Source"), qsTr("Local PipeWire graph · pw-dump · %1").arg(Qt.formatTime(new Date(graph.checked), "hh:mm:ss"))],
            [qsTr("Reading the graph"), qsTr("Paths follow links and paired filters. A virtual output may process audio outside the visible graph. Expand any output to see its port and node name.")]
        ]
    }
}
