pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC
import org.kde.plasma.plasma5support as Support

PlasmoidItem {
    id: root

    // KPackage may live in a user or system data directory, including spaces.
    readonly property string script: decodeURIComponent(Qt.resolvedUrl("../code/routes.py").toString().slice(7))
    readonly property string command: "python3 -I '" + script.replace(/'/g, "'\\''") + "'"
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property bool panel: vertical || Plasmoid.formFactor === PlasmaCore.Types.Horizontal
    preferredRepresentation: panel ? compactRepresentation : fullRepresentation

    property var report: ({ state: "loading" })
    property double now: Date.now()
    property double lastResponse: Date.now()
    property string launchError: ""
    readonly property bool stale: now - (report.checked || lastResponse) > 15000
    readonly property var graph: stale ? ({state: "unknown", reason: qsTr("Updates stopped. Check Python 3 and the Plasma executable data engine.")}) : report
    readonly property string status: graph.state
    readonly property var output: graph.nodes ? graph.nodes[graph.defaultId] : null
    readonly property string headline: {
        switch (status) {
        case "active": return graph.active === 1 ? qsTr("1 active stream") : qsTr("%1 active streams").arg(graph.active)
        case "idle": return qsTr("No active streams")
        case "error": return qsTr("PipeWire error")
        case "notice": return qsTr("Check routing")
        case "unknown": return stale ? qsTr("Updates stopped") : qsTr("Graph unavailable")
        default: return qsTr("Reading PipeWire…")
        }
    }
    readonly property string detail: {
        if (graph.reason) return graph.reason
        if (graph.issues?.length) return graph.issues[0]
        if (graph.notes?.length) return graph.notes[0]
        if (output) {
            const defaultText = qsTr("Default: %1").arg(output.label) + (output.muted ? qsTr(" · Muted") : "")
            const destinations = []
            for (const stream of graph.routes) {
                for (const path of stream.paths) {
                    const end = path.hops[path.hops.length - 1]
                    if (path.active && !destinations.includes(end)) destinations.push(end)
                }
            }
            if (destinations.length && (destinations.length > 1 || destinations[0] !== output.id)) {
                const names = destinations.map(id => graph.nodes[id].label).join(", ")
                return qsTr("To: %1").arg(names) + "\n" + defaultText
            }
            return defaultText
        }
        return ""
    }
    readonly property color accent: status === "error" ? Kirigami.Theme.negativeTextColor
        : status === "notice" ? Kirigami.Theme.neutralTextColor
        : status === "active" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.textColor
    readonly property string symbol: status === "error" ? "dialog-error-symbolic"
        : status === "notice" ? "dialog-warning-symbolic" : status === "unknown" ? "dialog-question-symbolic"
        : status === "active" ? "audio-volume-high-symbolic" : "audio-card-symbolic"

    function receive(data) {
        lastResponse = Date.now()
        try {
            const next = JSON.parse(data.stdout || "")
            if (!next.checked || !["unknown", "active", "idle", "notice", "error"].includes(next.state)
                    || (next.state !== "unknown" && !(next.nodes && next.routes && next.outputs)))
                throw new Error("Invalid snapshot")
            report = next
        } catch (error) {
            report = {state: "unknown", reason: (data.stderr || qsTr("No valid report. Check Python 3 and reinstall the widget.")).trim().slice(0, 220)}
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = Date.now()
    }
    Support.DataSource {
        engine: "executable"
        connectedSources: [root.command]
        interval: root.expanded || !root.panel ? 2000 : 5000
        onNewData: (source, data) => root.receive(data)
    }
    Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (data["exit code"] !== 0)
                root.launchError = (data.stderr || qsTr("Could not start %1").arg(source)).trim().slice(0, 160)
        }
    }

    toolTipMainText: headline
    toolTipSubText: detail
    toolTipTextFormat: Text.PlainText
    compactRepresentation: Item {
        Layout.minimumWidth: panelRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.preferredWidth: Layout.minimumWidth
        Layout.minimumHeight: panelRow.implicitHeight
        Layout.preferredHeight: panelRow.implicitHeight + Kirigami.Units.smallSpacing * 2
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: root.headline + ". " + root.detail
        Accessible.onPressAction: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        Keys.onReturnPressed: root.expanded = !root.expanded
        MouseArea {
            anchors.fill: parent
            onClicked: root.expanded = !root.expanded
        }
        RowLayout {
            id: panelRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing
            Kirigami.Icon {
                source: root.symbol
                color: root.accent
                isMask: true
                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                implicitHeight: implicitWidth
            }
            PC.Label {
                visible: !root.vertical
                text: root.status === "active" ? String(root.graph.active) : root.status === "idle" ? qsTr("Idle")
                    : root.status === "error" ? qsTr("Error") : root.status === "notice" ? qsTr("Check") : "?"
            }
        }
    }

    fullRepresentation: Item {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 16
        Layout.preferredWidth: Kirigami.Units.gridUnit * 23
        Layout.minimumHeight: Kirigami.Units.gridUnit * 15
        Layout.preferredHeight: Kirigami.Units.gridUnit * 26
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.largeSpacing
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.largeSpacing
                Kirigami.Icon {
                    implicitWidth: Kirigami.Units.iconSizes.medium
                    implicitHeight: implicitWidth
                    source: root.symbol
                    isMask: true
                    color: root.accent
                }
                ColumnLayout {
                    spacing: 2
                    PC.Label {
                        text: root.headline
                        Layout.fillWidth: true
                        font.weight: Font.DemiBold
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
                        wrapMode: Text.Wrap
                    }
                    PC.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        textFormat: Text.PlainText
                        text: root.detail
                        wrapMode: Text.Wrap
                        maximumLineCount: 3
                        elide: Text.ElideRight
                        opacity: 0.85
                    }
                }
            }
            PC.TabBar {
                id: tabs
                visible: !!root.graph.nodes
                Layout.fillWidth: true
                PC.TabButton { text: qsTr("Routes") }
                PC.TabButton { text: root.graph.outputs ? qsTr("Outputs (%1)").arg(root.graph.outputs.length) : qsTr("Outputs") }
                PC.TabButton { text: qsTr("Details") }
            }
            PC.ScrollView {
                id: view
                Layout.fillHeight: true
                Layout.fillWidth: true
                Layout.minimumHeight: 0
                Layout.minimumWidth: 0
                contentWidth: availableWidth
                clip: true
                Connections {
                    target: tabs
                    function onCurrentIndexChanged() { (view.contentItem as Flickable).contentY = 0 }
                }
                ColumnLayout {
                    width: view.availableWidth
                    spacing: Kirigami.Units.largeSpacing
                    Routes {
                        Layout.fillWidth: true
                        visible: tabs.currentIndex === 0 && !!root.graph.nodes
                        graph: root.graph
                    }
                    Diagnostics {
                        Layout.fillWidth: true
                        visible: tabs.currentIndex !== 0 || !root.graph.nodes
                        graph: root.graph
                        outputsPage: tabs.currentIndex === 1 && !!root.graph.nodes
                    }
                }
            }
            Kirigami.Separator { Layout.fillWidth: true }
            PC.Label {
                visible: root.launchError.length > 0
                Layout.fillWidth: true
                text: root.launchError
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                Repeater {
                    model: ["mixer", "routing", "graph"]
                    delegate: PC.Button {
                        id: tool
                        required property string modelData
                        readonly property string program: root.graph.tools?.[modelData] || ""
                        visible: program.length > 0
                        text: modelData === "mixer" ? qsTr("Mixer") : modelData === "graph" ? qsTr("Graph") : qsTr("Routing")
                        Accessible.description: program
                        PC.ToolTip.text: program
                        PC.ToolTip.visible: hovered
                        onClicked: {
                            root.launchError = ""
                            launcher.connectSource(tool.program)
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                PC.Label {
                    Layout.minimumWidth: 0
                    elide: Text.ElideLeft
                    text: root.graph.checked ? Qt.formatTime(new Date(root.graph.checked), "hh:mm:ss") : "—"
                    font: Kirigami.Theme.smallFont
                    opacity: 0.8
                    Accessible.name: qsTr("Last checked: %1").arg(text)
                }
            }
        }
    }
}

